# Architecture — Bible Study Translation Tool

Full logic flow across all three pipeline phases, with tool choices and design rationale.

---

```mermaid
flowchart TD
    START(["`**CLI Entry Point**
    src/main.py full -s DATE -e DATE`"]) --> DL_RANGE

    subgraph DOWNLOADER["📥 PHASE 1 — Downloader  (requests + urllib3)"]
        direction TB
        DL_RANGE["download_date_range()
        iterate each day in range"]
        DL_RANGE --> WARMUP

        WARMUP["_warm_up_session()
        GET homepage → acquire cookies
        human delay 2–5s
        Why: server sees a real browsing session"]
        WARMUP --> LOOP_DAY

        LOOP_DAY{"File already
        cached & > 10 KB?"}
        LOOP_DAY -- Yes --> SKIP_DL["Skip ✅"]
        LOOP_DAY -- No --> BUILD_URL

        BUILD_URL["_build_pdf_url()
        year + quarter (q1–q4) + MM + DD
        → su101.net/su101/2026q1/big5/0116.pdf
        Why: files are public, no login needed"]
        BUILD_URL --> ROTATE

        ROTATE["_maybe_rotate_session()
        rotate UA + cookies every 8–15 downloads
        Why: prevents fingerprinting over long runs"]
        ROTATE --> ATTEMPT

        ATTEMPT["GET pdf_url
        Referer: quarter index page
        stream=True, timeout=120s
        Why: Referer mimics organic navigation"]

        ATTEMPT --> STATUS{HTTP status?}
        STATUS -- "200 OK" --> STREAM
        STATUS -- "403 Forbidden" --> B403["backoff 60×attempt s
        rotate session + re-warm
        retry up to 3×"]
        STATUS -- "429 Rate-limit" --> B429["backoff 120×attempt s
        retry up to 3×"]
        STATUS -- "5xx" --> BURLS["urllib3 Retry adapter
        auto-retries 500/502/503/504
        Why: transient server errors only"]
        STATUS -- "Network error" --> BNET["backoff 30×attempt s
        recreate session + re-warm"]
        B403 & B429 & BNET --> ATTEMPT

        STREAM["stream-write PDF in 8 KB chunks
        count downloaded bytes"]
        STREAM --> VALIDATE{"downloaded > 10 KB?"}
        VALIDATE -- No --> DELETE["delete file
        raise exception — likely HTML error page"]
        VALIDATE -- Yes --> SAVED["✅ saved YYYYMMDD.pdf
        to downloads/"]

        SAVED --> INTER_WAIT["inter-file wait
        10–45 s normal
        60–180 s random 15% of the time
        Why: mimics human reading/clicking pace"]
        SKIP_DL --> INTER_WAIT
        INTER_WAIT --> LOOP_DAY
    end

    SAVED --> TR_IN

    subgraph TRANSLATOR["🤖 PHASE 2 — Translation  (Anthropic Claude API)"]
        direction TB
        TR_IN["translate_blocks()
        receive all block dicts from PDF"]

        TR_IN --> BATCH["translate_batch()
        chunk blocks into groups of 20
        Why: fewer API round-trips, better
        cross-block terminology consistency"]

        BATCH --> PROMPT["Build numbered prompt
        '1. 〔Chinese〕\n2. 〔Chinese〕…'
        + system prompt (devotional spec)"]

        PROMPT --> CLAUDE["client.messages.create()
        model: claude-opus-4-6
        max_tokens: 4096
        Why: Claude exceeds other models at
        structured theological re-authoring"]

        CLAUDE --> RATE{Rate limited?}
        RATE -- Yes --> SLEEP60["sleep 60 s
        retry entire batch
        fallback: translate span-by-span"]
        SLEEP60 --> CLAUDE
        RATE -- No --> PARSE

        PARSE["_parse_numbered_response()
        match '1.' '2.' prefixes
        missing lines → keep original Chinese
        Why: graceful partial-failure recovery"]

        PARSE --> SYSCHECK["System prompt hard rules enforced by Claude:
        ① Zero Chinese characters in output
        ② All 8 sections present
        ③ WEB scripture verbatim
        ④ Exactly 3 teaching points"]

        SYSCHECK --> TR_OUT["✅ List of English strings
        one per original block"]
    end

    TR_OUT --> PDF_IN

    subgraph PDF_GEN["📄 PHASE 3 — PDF Generation  (PyMuPDF / fitz)"]
        direction TB
        PDF_IN["create_translated_pdf()
        open original PDF with fitz.open()
        Why: PyMuPDF edits PDFs in-place —
        preserves images, backgrounds, borders"]

        PDF_IN --> GROUP["group blocks by page number"]
        GROUP --> PAGE_LOOP["for each page…"]

        PAGE_LOOP --> REDACT["add_redact_annot() per block bbox
        fill=(1,1,1) white rectangle
        apply_redactions(images=PDF_REDACT_IMAGE_NONE)
        Why: erases Chinese glyphs only,
        images/graphics are untouched"]

        REDACT --> INSERT_LOOP["for each block on page…"]

        INSERT_LOOP --> DECODE["decode packed int color
        → (r, g, b) floats
        Why: preserve original text colour"]

        DECODE --> TRY_INSERT["insert_textbox() with word-wrap
        fonts tried: helv → tiro → cour
        Why: PyMuPDF built-ins, no external
        font files required"]

        TRY_INSERT --> SHRINK{"fits at current size?"}
        SHRINK -- "ratio 1.0×" --> OK["✅ inserted — status: ok"]
        SHRINK -- No --> SHRINK2["retry 0.85× → 0.70× → 0.55× → 0.45×"]
        SHRINK2 --> SHRINK3{"fits now?"}
        SHRINK3 -- Yes --> SHRUNK["✅ inserted — status: shrunk"]
        SHRINK3 -- No --> EXPAND["expand rect rightward
        to page_width − 30 pt margin
        retry 1.0× → 0.85× → 0.70× → 0.55×"]

        EXPAND --> EXPAND_OK{"fits in expanded rect?"}
        EXPAND_OK -- Yes --> EXPANDED["✅ inserted — status: expanded"]
        EXPAND_OK -- No --> FALLBACK["force insert at 5 pt min size
        status: overflow_fallback
        Why: always produce readable output,
        never silently drop content"]

        OK & SHRUNK & EXPANDED & FALLBACK --> NEXT_BLOCK["next block…"]
        NEXT_BLOCK --> INSERT_LOOP

        INSERT_LOOP --> SAVE_PDF["doc.save(output_path)
        → translated/translated_YYYYMMDD.pdf"]
    end

    SAVE_PDF --> END(["`**Done**
    translated PDF with preserved layout`"])

    style DOWNLOADER fill:#e8f4fd,stroke:#2196F3,color:#000
    style TRANSLATOR fill:#f3e5f5,stroke:#9C27B0,color:#000
    style PDF_GEN fill:#e8f5e9,stroke:#4CAF50,color:#000
```

---

## Phase 1 — Downloader (`requests` + `urllib3`)

**Why `requests` over Selenium?**
The PDFs are publicly accessible static files — no JavaScript rendering or login is required. `requests` has no external binary dependency, never breaks on browser/driver version mismatches, and is orders of magnitude lighter.

| Design decision | Rationale |
|---|---|
| Session warm-up (visit homepage first) | Acquires real cookies so subsequent PDF requests look like organic navigation |
| `Referer` header set to quarter index page | Matches what a real user would click from (`/su101/2026q1/`) |
| Random User-Agent from pool of 5 | Avoids consistent browser fingerprint |
| Session rotation every 8–15 downloads | Prevents long-run fingerprinting via cookie tracking |
| 403 → rotate session + re-warm | Server blocked the identity; fresh identity fixes it |
| 429 → wait longer, same session | Pure rate-limit; session itself is fine |
| 5xx → urllib3 `Retry` adapter | Transient infrastructure errors; automatic low-level retry |
| Size validation (< 10 KB = rejected) | HTML error pages are small; real PDFs are not |
| Inter-file wait 10–45 s + occasional 60–180 s | Models human reading pace between page views |

---

## Phase 2 — Translation (Anthropic Claude API)

**Why Claude over other models?**
The task is *theological re-authoring*, not word-for-word translation. The system prompt enforces 4 hard rules across the full devotional structure. Smaller or cheaper models fail to maintain this structure reliably across all 8 required sections.

| Design decision | Rationale |
|---|---|
| Batch size of 20 blocks per API call | Fewer round-trips; Claude sees surrounding context for consistent terminology |
| Numbered prompt format (`1. …\n2. …`) | Deterministic parsing of multi-item responses |
| `_parse_numbered_response()` with original fallback | Partial API failure never crashes the pipeline — missing lines retain source text |
| Rate-limit retry → span-by-span fallback | Guarantees eventual completion even under sustained throttling |
| System prompt hard rules (pre- and post-writing checks) | Claude self-verifies before returning output, catching zero-Chinese and section-count errors |

---

## Phase 3 — PDF Generation (PyMuPDF / `fitz`)

**Why PyMuPDF?**
It edits PDFs in-place at the byte level via redaction annotations. All images, decorative borders, and background graphics are completely untouched — only the text glyphs are replaced.

| Design decision | Rationale |
|---|---|
| `add_redact_annot()` + `apply_redactions(images=PDF_REDACT_IMAGE_NONE)` | Surgically erases only text glyphs; images/backgrounds survive |
| Block-level bbox (not span-level) | Larger target rect allows English word-wrap without immediate overflow |
| Font cascade: `helv → tiro → cour` | All PyMuPDF built-ins — no external font files needed |
| Size shrink cascade: 1.0× → 0.85× → 0.70× → 0.55× → 0.45× | Progressive fit; preserves readability as long as possible |
| Bbox expansion rightward to `page_width − 30 pt` | Extra space before resorting to tiny fonts |
| 5 pt floor (`overflow_fallback`) | Content is never silently dropped — something always appears |
| Packed int color decoded to `(r, g, b)` | Preserves the original heading/body colour hierarchy from the Chinese PDF |
