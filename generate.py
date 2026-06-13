"""
Content generation via Claude API.
Generates batches of motivation/quote posts with captions and hashtags.
Uses prompt caching on the system prompt to reduce cost.
"""

import json
import logging
import re
from pathlib import Path

import anthropic

import config
import db

logger = logging.getLogger(__name__)

_client = anthropic.Anthropic(api_key=config.ANTHROPIC_API_KEY)

SYSTEM_PROMPT = """You are a professional Instagram content creator specializing in motivational and inspirational content for a faceless page.

Your audience: ambitious 18-35 year olds focused on personal growth, mindset, and success.

CONTENT RULES:
- Quotes must be max 20 words — short, punchy, memorable
- No political, religious, or controversial content
- No financial advice or health claims
- No toxic positivity ("just think positive!") — be real and grounded
- Original quotes should feel authentic, not generic
- Attributed quotes must be accurate — only attribute to real, well-known figures

CAPTION RULES:
- 150-250 words
- Open with a hook (story, statistic, or bold statement)
- Expand on the quote's meaning with a personal/relatable angle
- End with a clear CTA: "Save this", "Share this", "Drop a YES if this resonates", "Tag someone who needs to hear this"
- Natural, conversational tone — not corporate

HASHTAG RULES:
- Exactly 30 hashtags
- Mix of sizes: 5 mega (10M+ posts) + 15 mid-tier (500K-5M) + 10 micro (under 500K)
- Must be relevant to the quote's specific topic

OUTPUT FORMAT — return a valid JSON array of post objects:
[
  {
    "quote": "The quote text that goes on the image",
    "author": "Name or null for original",
    "caption": "The full Instagram caption",
    "hashtags": ["hashtag1", "hashtag2", ...],
    "style_tag": "stoic"
  }
]

Return ONLY the JSON array. No explanation, no markdown fences."""

STYLE_PROMPTS = {
    "stoic": "Generate {n} posts in the STOIC style: short classical wisdom quotes. Think Marcus Aurelius, Seneca, Epictetus. Can be attributed or original in that style. Themes: resilience, self-discipline, facing adversity, the present moment.",
    "affirmation": "Generate {n} posts in the AFFIRMATION style: first-person present-tense self-talk. e.g. 'I am exactly where I need to be.' Empowering, internal, personal. Themes: self-belief, identity, worthiness.",
    "challenge": "Generate {n} posts in the CHALLENGE style: direct second-person call-to-action. e.g. 'Stop waiting for the right time. It doesn't exist.' Bold, confrontational, energizing. Themes: action, urgency, excuses.",
    "micro_lesson": "Generate {n} posts in the MICRO LESSON style: one crisp insight framed as a lesson. e.g. 'The people who succeed aren't more talented. They just quit less.' Observational, wise, often surprising.",
    "question_hook": "Generate {n} posts in the QUESTION HOOK style: a rhetorical question that makes viewers reflect. e.g. 'What would you attempt if you knew failure wasn't permanent?' Introspective, open-ended.",
    "contrast": "Generate {n} posts in the CONTRAST style: structural opposition — before/after, either/or, then/now. e.g. 'Yesterday's mistakes. Today's lessons. Tomorrow's strength.' Rhythmic, memorable.",
}

MEGA_HASHTAGS = [
    "motivation", "inspiration", "mindset", "quotes", "success"
]


def _get_next_style() -> str:
    state_file = config.STYLE_STATE_FILE
    state_file.parent.mkdir(parents=True, exist_ok=True)

    current_index = 0
    if state_file.exists():
        try:
            current_index = int(state_file.read_text().strip())
        except ValueError:
            current_index = 0

    style = config.STYLES[current_index % len(config.STYLES)]
    state_file.write_text(str((current_index + 1) % len(config.STYLES)))
    return style


def _jaccard_similarity(a: str, b: str) -> float:
    tokens_a = set(a.lower().split())
    tokens_b = set(b.lower().split())
    if not tokens_a or not tokens_b:
        return 0.0
    return len(tokens_a & tokens_b) / len(tokens_a | tokens_b)


def _is_duplicate(quote: str, existing: set, threshold: float = 0.5) -> bool:
    return any(_jaccard_similarity(quote, ex) > threshold for ex in existing)


def _parse_response(text: str) -> list[dict]:
    text = text.strip()
    match = re.search(r"\[.*\]", text, re.DOTALL)
    if match:
        text = match.group(0)
    return json.loads(text)


def generate_batch(count: int = 5) -> int:
    style = _get_next_style()
    existing_quotes = db.get_all_quotes()

    user_prompt = STYLE_PROMPTS[style].format(n=count)

    logger.info("Generating %d posts in style '%s'", count, style)

    response = _client.messages.create(
        model=config.CLAUDE_MODEL,
        max_tokens=4096,
        messages=[
            {
                "role": "user",
                "content": [
                    {
                        "type": "text",
                        "text": SYSTEM_PROMPT,
                        "cache_control": {"type": "ephemeral"},
                    },
                    {
                        "type": "text",
                        "text": user_prompt,
                    },
                ],
            }
        ],
    )

    input_tokens = response.usage.input_tokens
    output_tokens = response.usage.output_tokens

    try:
        posts = _parse_response(response.content[0].text)
    except (json.JSONDecodeError, IndexError, AttributeError) as e:
        logger.error("Failed to parse Claude response: %s", e)
        logger.debug("Raw response: %s", response.content[0].text if response.content else "empty")
        return 0

    saved = 0
    for post in posts:
        quote = post.get("quote", "").strip()
        if not quote:
            continue
        if _is_duplicate(quote, existing_quotes):
            logger.info("Skipping duplicate: %s", quote[:50])
            continue

        post["style_tag"] = style
        post_id = db.insert_post(post)
        existing_quotes.add(quote)
        saved += 1
        logger.info("Saved post #%d: %s", post_id, quote[:60])

    db.log_generation(count, saved, config.CLAUDE_MODEL, input_tokens, output_tokens)
    logger.info("Generated %d/%d posts (style: %s, tokens: %d in / %d out)",
                saved, count, style, input_tokens, output_tokens)
    return saved
