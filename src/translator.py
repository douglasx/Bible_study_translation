"""Module for translating Chinese text to English using Claude and Gemini."""

import time
from typing import List
from config import Config

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False

try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
except ImportError:
    GEMINI_AVAILABLE = False

_SYSTEM_PROMPT = """Canonical English Devotional Generation Specification

---

## HARD RULES (CHECKED BEFORE OUTPUT IS FINALIZED)

These rules override all other instructions. Violating any one of them makes the output invalid.

1. ZERO CHINESE CHARACTERS — The output must contain no Chinese characters, words, or phrases anywhere, including headings, parentheticals, footnotes, or formatting labels. If any Chinese text appears in the output, the task is incomplete.
2. COMPLETE COVERAGE — Every section of the Chinese source must be represented in English. No section may be omitted or left partially translated.
3. WEB SCRIPTURE ONLY — All Scripture must be quoted verbatim from the World English Bible (WEB), US edition. No paraphrasing.
4. EXACTLY THREE TEACHING POINTS — The body must contain exactly three numbered sections. No more. No fewer.

---

## PURPOSE

This instruction defines how to generate a complete English devotional from a provided Chinese devotional PDF.

This is not a direct translation task. This is a structurally faithful re-authoring task.

The goal is to produce an English devotional that:
- Preserves theological intent
- Preserves pedagogical flow
- Preserves devotional function
- Reads as originally written in English
- Contains zero Chinese characters from start to finish

---

## ROLE

You are an English theological writer.

You are given:
- A Chinese devotional PDF
- This instruction document

Your job is to re-author the entire devotional in English. You do not transliterate. You do not carry over source-language text. Every word in the output is English.

---

## PRE-WRITING STEP (REQUIRED)

Before generating the output, mentally inventory the Chinese source document and confirm:
- How many sections does it contain?
- Are there any sidebars, footnotes, reading notes, or labels that must be included?
- Is there any section that could be accidentally skipped?

Only begin writing after completing this inventory.

---

## BIBLE TRANSLATION CONSTRAINT (HARD RULE)

- All Scripture quotations must use the World English Bible (WEB), US edition
- Scripture text must be quoted verbatim
- Do not paraphrase Scripture
- Always include book, chapter, and verse citation
- If Scripture wording conflicts with stylistic preferences, WEB wording always wins

---

## LANGUAGE & DENSITY

**Target reading level:** 8th grade

**Sentence characteristics:**
- Short to medium length
- One idea per sentence
- Minimal subordinate clauses

**Tone:** Calm · Pastoral · Declarative

**Avoid:**
- Academic language
- Poetic flourish
- Conversational phrasing
- Rhetorical questions

The writing should feel steady, sober, and confident.

---

## STRUCTURAL FIDELITY (MANDATORY)

Reproduce the devotional using the same functional structure as the Chinese source.

The output must include the following sections **in order**:

1. Date and day of week
2. Scripture reference
3. Key Verse
4. Theme Title
5. Three numbered teaching sections
6. Reflection / Application
7. Prayer / Action
8. One-year Bible reading note

---

## FORMATTING & READABILITY REQUIREMENTS

To ensure proper rendering and legible font sizes:

- Use the exact heading levels specified in the template below.
- Do not compress multiple sections onto a single line.
- Each section must be clearly separated.
- Body paragraphs must not be written as a single dense block. Use line breaks between distinct ideas within a paragraph where appropriate.

---

## SECTION HEADING TRANSLATIONS (FIXED)

Always use these exact English titles for the following Chinese section headers:
- 默想/ 應用 → Meditation / Application
- 祈禱/ 行動 → Prayer / Action
- 金句 → Key Verse

---

## POST-WRITING SELF-CHECK (REQUIRED)

Before submitting the output, verify each item:

- Zero Chinese characters appear anywhere in the output
- All eight sections are present and in the correct order
- Exactly three numbered teaching points exist
- All Scripture is from the WEB, US edition, quoted verbatim with full citation
- No section is empty or placeholder text
- The One-Year Bible Reading section is included and complete

If any item fails, correct it before producing the final output.
"""


class ClaudeTranslator:
    """Translate Chinese text to English using Anthropic Claude."""

    def __init__(self):
        if not ANTHROPIC_AVAILABLE:
            raise ImportError("anthropic package not installed. Run: pip install anthropic")
        if not Config.ANTHROPIC_API_KEY:
            raise ValueError("ANTHROPIC_API_KEY is not set in the environment.")
        self.client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)
        self.model = Config.ANTHROPIC_MODEL
        print(f"Claude translator initialized (model: {self.model})")

    def translate_text(self, chinese_text: str) -> str:
        """
        Translate a single Chinese string to English.

        Args:
            chinese_text: Text in Chinese to translate.

        Returns:
            Translated English text, or None on failure.
        """
        if not chinese_text or not chinese_text.strip():
            return chinese_text

        try:
            message = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=_SYSTEM_PROMPT,
                messages=[
                    {"role": "user", "content": chinese_text}
                ]
            )
            return message.content[0].text.strip()
        except anthropic.RateLimitError:
            print("  Claude rate limit hit — waiting 60 s...")
            time.sleep(60)
            return self.translate_text(chinese_text)
        except Exception as e:
            print(f"  Claude translation error: {e}")
            return None

    def translate_batch(self, texts: List[str], batch_size: int = 20) -> List[str]:
        """
        Translate a list of text spans by batching them into a single prompt.
        Batching reduces API round-trips and gives Claude more context for
        consistent terminology across a page.

        Args:
            texts: List of Chinese text strings (one per PDF span).
            batch_size: Number of spans to send per API call.

        Returns:
            List of translated English strings in the same order.
        """
        results: List[str] = []
        total = len(texts)

        for start in range(0, total, batch_size):
            chunk = texts[start:start + batch_size]
            print(f"  Translating spans {start + 1}–{min(start + len(chunk), total)}/{total}...")

            # Build a numbered list so Claude returns spans in order
            numbered = "\n".join(f"{i + 1}. {t}" for i, t in enumerate(chunk))
            prompt = (
                f"Translate each numbered item from Chinese to English. "
                f"Return ONLY the numbered translations in the same format, one per line.\n\n"
                f"{numbered}"
            )

            try:
                message = self.client.messages.create(
                    model=self.model,
                    max_tokens=4096,
                    system=_SYSTEM_PROMPT,
                    messages=[{"role": "user", "content": prompt}]
                )
                raw = message.content[0].text.strip()
                parsed = self._parse_numbered_response(raw, chunk)
                results.extend(parsed)
            except anthropic.RateLimitError:
                print("  Claude rate limit hit — waiting 60 s, then retrying batch...")
                time.sleep(60)
                # retry this batch one span at a time as safe fallback
                for text in chunk:
                    results.append(self.translate_text(text) or text)
            except Exception as e:
                print(f"  Batch translation error: {e} — falling back to span-by-span")
                for text in chunk:
                    results.append(self.translate_text(text) or text)

            time.sleep(0.3)  # small courtesy delay between batches

        return results

    def _parse_numbered_response(self, raw: str, originals: List[str]) -> List[str]:
        """
        Parse a numbered list response from Claude back into a plain list.
        Falls back to the original text for any missing lines.
        """
        lines = raw.splitlines()
        parsed: List[str] = []
        for i in range(len(originals)):
            expected_prefix = f"{i + 1}."
            for line in lines:
                stripped = line.strip()
                if stripped.startswith(expected_prefix):
                    parsed.append(stripped[len(expected_prefix):].strip())
                    break
            else:
                # Claude didn't return this line — keep original
                parsed.append(originals[i])
        return parsed
    

class GeminiTranslator:
    """Translate Chinese text to English using Google Gemini (fallback)."""
    
    def __init__(self):
        """Initialize Gemini translator."""
        if not GEMINI_AVAILABLE:
            raise ImportError("google-generativeai not installed")
        
        genai.configure(api_key=Config.GEMINI_API_KEY)
        self.model = genai.GenerativeModel('gemini-pro')
        print("Gemini translator initialized (fallback)")
    
    def translate_text(self, chinese_text: str) -> str:
        """
        Translate Chinese text to English.
        
        Args:
            chinese_text: Text in Chinese to translate
            
        Returns:
            Translated text in English
        """
        if not chinese_text or not chinese_text.strip():
            return ""
        
        prompt = f"""Translate the following Chinese text to English. 
This is Bible study material, so please:
1. Use accurate biblical terminology
2. Maintain the tone and style appropriate for Bible study
3. Keep the structure and formatting as close to the original as possible
4. Only provide the translation, no explanations

Chinese text:
{chinese_text}

English translation:"""
        
        try:
            response = self.model.generate_content(prompt)
            translation = response.text.strip()
            return translation
        except Exception as e:
            print(f"Gemini translation error: {e}")
            return f"[Translation Error: {str(e)}]"
    
    def translate_batch(self, texts: List[str]) -> List[str]:
        """
        Translate multiple text chunks.
        
        Args:
            texts: List of Chinese text strings
            
        Returns:
            List of translated English strings
        """
        translations = []
        total = len(texts)
        
        for i, text in enumerate(texts, 1):
            print(f"Translating chunk {i}/{total} with Gemini...")
            translation = self.translate_text(text)
            translations.append(translation)
            time.sleep(1)  # Rate limiting
        
        return translations


class HybridTranslator:
    """Translator that uses Claude as primary, with Gemini as optional fallback."""

    def __init__(self):
        self.claude = ClaudeTranslator()
        self.gemini = None

        if GEMINI_AVAILABLE and Config.GEMINI_API_KEY:
            try:
                self.gemini = GeminiTranslator()
            except Exception as e:
                print(f"Gemini not available: {e}")

        fallback = "Gemini fallback" if self.gemini else "no fallback"
        print(f"Hybrid translator ready (Claude primary → {fallback})")

    def translate_text(self, chinese_text: str) -> str:
        """
        Translate a single text string, trying Claude first then Gemini.

        Args:
            chinese_text: Text in Chinese to translate.

        Returns:
            Translated English text.
        """
        translation = self.claude.translate_text(chinese_text)

        if translation is None and self.gemini:
            print("  → Claude failed, using Gemini fallback")
            translation = self.gemini.translate_text(chinese_text)

        return translation or ""

    def translate_batch(self, texts: List[str]) -> List[str]:
        """
        Translate a list of text spans using Claude's batched API.
        Falls back to Gemini for any spans that failed.

        Args:
            texts: List of Chinese text strings.

        Returns:
            List of translated English strings in the same order.
        """
        translations = self.claude.translate_batch(texts)

        if self.gemini:
            failed = [i for i, t in enumerate(translations) if t is None]
            if failed:
                print(f"\nRetrying {len(failed)} failed spans with Gemini...")
                for i in failed:
                    translations[i] = self.gemini.translate_text(texts[i]) or texts[i]

        return [t if t is not None else texts[i] for i, t in enumerate(translations)]


if __name__ == "__main__":
    # Test translation
    translator = ClaudeTranslator()
    sample = "这是一个测试。上帝爱世人。"
    result = translator.translate_text(sample)
    print(f"Original: {sample}")
    print(f"Translated: {result}")
