# Directive 02 — The Complete Markdown Rendering Reference (VERBATIM)

> Source: operator message appendix, 2 September 2026. Saved verbatim, unedited.
> Status: **binding build specification** for all markdown rendering in the platform.
> See also: ADR-0005 (markdown stack) in `../architecture/decision-log.md`.

---

# The Complete Markdown Rendering Reference
### What a "best-in-class" Markdown renderer *should* support — specs, extensions, engines, pitfalls, and sources

> Compiled September 2026. Scope: CommonMark core, GitHub Flavored Markdown (GFM), the wider ecosystem of "extended" syntax (math, diagrams, callouts, etc.), renderer/parser implementations across languages, known edge-case landmines, and security requirements.

---

## 1. The Foundation Layer — CommonMark

CommonMark is the closest thing to a formal, unambiguous spec for "vanilla" Markdown. Any serious renderer should be CommonMark-compliant first, then layer extensions on top.

- **Spec & reference implementations (C and JS):** github.com/commonmark/commonmark-spec
- **Spec text (current):** github.com/commonmark/commonmark-spec/blob/master/spec.txt
- **Interactive spec tester ("dingus"):** spec.commonmark.org/dingus
- **Discussion forum (use this, not GitHub issues, for open-ended questions):** talk.commonmark.org
- **Changelog of spec revisions:** spec.commonmark.org/changelog.txt
- **Background essay:** "CommonMark: A Formal Specification For Markdown" — Smashing Magazine, smashingmagazine.com/2020/12/commonmark-formal-specification-markdown

### 1.1 What CommonMark itself guarantees

| Category | Elements a renderer must get right |
|---|---|
| **Block structure** | Paragraphs, ATX headings (`#`–`######`), Setext headings (`===`/`---` underlines), thematic breaks (`---`, `***`, `___`), blockquotes (including lazy continuation), indented code blocks (4-space), fenced code blocks (`` ``` `` or `~~~`), HTML blocks (7 distinct "types" per spec), link reference definitions |
| **Lists** | Bullet lists (`-`, `*`, `+`), ordered lists (`1.` or `1)`), tight vs. loose lists, list nesting via indentation, lists interrupting paragraphs, the "first number sets start" rule, "changing bullet/marker style starts a new list" rule |
| **Inline** | Emphasis (`*x*`/`_x_`) and strong emphasis (`**x**`/`__x__`) via the delimiter-run algorithm, code spans (`` `x` ``, with backtick-count matching), links (inline, reference, shortcut, collapsed), images, autolinks (`<https://...>`), raw inline HTML, hard line breaks (2+ trailing spaces or `\`), backslash escapes, entity/character references |
| **Whitespace & tabs** | Precise tab-expansion rules, the 4-space indentation threshold for code, whitespace stripping in setext headings |

### 1.2 Why CommonMark exists — the ambiguity problem

Original Markdown (Gruber, 2004) was never a formal grammar — just a Perl script and prose description — so every implementation (Markdown.pl, PHP Markdown, Python-Markdown, Redcarpet, Discount, marked, etc.) diverged in edge cases. CommonMark was built by John MacFarlane by cross-testing implementations with **BabelMark 2** and formalizing behavior, especially around the two gnarliest areas:

- **Emphasis/strong-emphasis delimiter matching** — genuinely one of the most argued-over parts of the spec. See live discussion: talk.commonmark.org/t/i-dont-understand-how-emphasis-is-parsed/3866 and the "multiple of 3" rule fix discussed in the changelog (`**foo*bar***` → `foo*bar` not `foobar**`).
- **List item interruption & lazy continuation** — when does indented content still belong to a list item vs. break out of it. Real-world bug reports on this are everywhere (see §5).

A renderer that is "spec-compliant" should pass the **~600+ CommonMark conformance test cases** shipped in `spec.txt`. This is the actual bar for "correct" — not vibes.

---

## 2. GitHub Flavored Markdown (GFM) — the de facto extension standard

- **Formal spec:** github.github.com/gfm (v0.29-gfm, last formally updated April 2019)
- **GFM is a strict superset of CommonMark.** Everything valid in CommonMark is valid in GFM.

### 2.1 The five official GFM extensions (this is the *whole* formal spec beyond CommonMark)

1. **Tables** — pipe-delimited, header separator row controls column alignment via colons (`:---`, `:---:`, `---:`)
2. **Task lists** — `- [ ]` / `- [x]` (and `- [X]`), nestable; interactive (clickable) only in GitHub Issues/PRs, static elsewhere
3. **Strikethrough** — `~~text~~` (note: single `~text~` is *not* part of GFM strikethrough — some renderers use single-tilde for subscript instead, a common source of confusion)
4. **Extended autolinks** — bare URLs, `www.` links, and email addresses auto-link without angle brackets
5. **A disallowed-raw-HTML "tag filter"** — a security-motivated denylist of dangerous tags even when raw HTML is otherwise permitted (`title`, `textarea`, `style`, `xmp`, `iframe`, `noembed`, `noframes`, `script`, `plaintext`)

Sources: docs.ropensci.org/commonmark/reference/extensions.html (documents the same 5 as implemented in the cmark-gfm C library extension list: table / strikethrough / autolink / tagfilter / tasklist)

### 2.2 GitHub's *renderer* goes further than the GFM spec

Important nuance found repeatedly in current sources: the **formal GFM spec has not been updated since 2019**, but GitHub's actual production renderer supports several things that are *not* in that spec document:

- **Alerts / callouts** — `> [!NOTE]`, `> [!TIP]`, `> [!IMPORTANT]`, `> [!WARNING]`, `> [!CAUTION]` (added 2023)
- **Mermaid diagrams** — fenced ` ```mermaid ` blocks rendered natively (since 2022)
- **Math** — `$...$` inline and `$$...$$` block, via MathJax-compatible rendering
- **Footnotes** — `[^1]` reference / `[^1]: text` definition
- **Emoji shortcodes** — `:rocket:`, gemoji set
- **@mentions and issue/PR cross-references** (`#123`, `user/repo#123`)

Sources: macmdviewer.com/blog/github-markdown-guide ("GitHub Markdown: Complete GFM Guide," 2026) and blog.markdowntools.com/posts/markdown-for-github-complete-workflow-guide — both explicitly flag that these features are **surface-dependent**: e.g. task lists are interactive in Issues but static in a README; `> [!NOTE]` renders as a styled callout in a README but as plain text in a GitHub Wiki. **A renderer claiming "GFM support" should be explicit about which of these two layers (spec vs. GitHub's actual product) it means.**

---

## 3. The "Should Probably Support" Extended Layer

None of the following are in CommonMark or the formal GFM spec, but they've become common enough across serious tools (Pandoc, Python-Markdown "Extra," PHP Markdown Extra, kramdown, MyST, Obsidian, Typora, Notion, docs generators) that a renderer aimed at technical/documentation use is expected to support most of them, usually via plugins.

### 3.1 Footnotes
`Some text.[^1]` ... `[^1]: The footnote body.` Multi-paragraph/definition-spanning footnotes are supported by indenting continuation lines one level. Python-Markdown's implementation explicitly mirrors PHP Markdown Extra's syntax for cross-compatibility.
Source: python-markdown.github.io/extensions/footnotes

### 3.2 Definition lists
```
Term
: Definition one
: Definition two
```
Renders to `<dl><dt>/<dd>`. Source: python-markdown "def_list" extension; pawamoy.github.io/markdown/reference/markdown/extensions

### 3.3 Admonitions / Callouts
Two competing syntaxes are both in wide use:
- **RST-style block syntax** (Python-Markdown `admonition` ext / MkDocs Material): `!!! note "Title"` followed by an indented block.
- **Blockquote-based "callouts" syntax** (GFM alerts, Obsidian, `markdown-callouts` package): `> [!NOTE]` — praised specifically because it **degrades gracefully**: a renderer with zero admonition support still shows a readable blockquote, whereas `!!! note` degrades to a raw, ugly line.
Sources: pypi.org/project/markdown-callouts (explicit "graceful degradation" comparison with screenshots), squidfunk.github.io/mkdocs-material (Admonition extension docs)

### 3.4 Attribute lists (IAL — Inline Attribute Lists)
`{: #id .class key="value" }` attaches HTML `id`/`class`/attributes to the *preceding* block or inline element. Originated in Maruku, adopted by Python-Markdown `attr_list`, kramdown, and PHP Markdown Extra. Renderer caveat: attribute lists only ever bind to the *immediate* parent — you cannot target an ancestor several levels up (e.g., you can't set attributes on a `<blockquote>` from inside it).
Source: python-markdown.github.io/extensions/attr_list

### 3.5 Math (LaTeX-style)
- Inline: `$formula$`; block/display: `$$formula$$` (also commonly ` ```math ` fenced blocks)
- Two dominant JS rendering engines with different tradeoffs:
  - **KaTeX** — much faster, synchronous, smaller subset of LaTeX commands
  - **MathJax** — slower but far more complete LaTeX coverage, native SVG output
- Renderers often ship both and let heavier formulas fall back to MathJax (example pattern documented in an Atlassian/Confluence integration writeup: community.atlassian.com/.../Enhanced-Markdown-for-Confluence)
- Mermaid itself can render KaTeX-based math *inside* flowchart/sequence diagram nodes as of Mermaid v10.9+: mermaid.js.org/config/math.html

### 3.6 Diagrams (Mermaid, PlantUML, GeoJSON, STL)
` ```mermaid ` fences for flowcharts/sequence/class/state/Gantt diagrams are now near-universal (GitHub, GitLab, Notion, Obsidian all render natively). Some renderer projects go further and support ` ```geojson `/` ```topojson ` → interactive Leaflet maps, or ` ```stl ` → rotating Three.js 3D model previews (seen in the `markdraft` project: pypi.org/project/markdraft).

### 3.7 Syntax highlighting for code fences
` ```language ` info-string triggers highlighting. Major engines, in rough order of what they optimize for:
- **highlight.js** — huge language coverage (190+), auto-detect mode, runs client-side
- **Prism.js** — lightweight, plugin-based, popular for static sites
- **Shiki** — uses real TextMate grammars (same as VS Code) for pixel-accurate theme fidelity; increasingly the default in modern static-site generators
- **Tree-sitter–based highlighting** — used by newer/faster Rust tools (e.g. `femark`, built on `pulldown-cmark` + tree-sitter) for incremental, AST-accurate highlighting rather than regex-based tokenizing

### 3.8 Typographic / inline extras (plugin-dependent, *not* guaranteed anywhere)
| Syntax | Effect | Notes |
|---|---|---|
| `==text==` | Highlight (`<mark>`) | Not CommonMark/GFM; Markdown Guide explicitly calls it uncommon |
| `~text~` | Subscript | **Collides visually** with GFM's `~~text~~` strikethrough — a frequently cited gotcha |
| `^text^` | Superscript | |
| `:shortcode:` | Emoji | Shortcode sets vary by platform — no universal registry |
| SMART quotes/dashes | `--`→–, `---`→—, `"`→“”, `...`→… | "Smarty" extension in Python-Markdown |
| Abbreviations `*[HTML]: HyperText Markup Language` | Renders `<abbr>` on matching text | Python-Markdown `abbr` extension |

Source for the highlight/sub/superscript/emoji cluster with explicit "plugin support required, not guaranteed" framing: meshworld.in/blog/web-dev/markdown/extended-syntax

### 3.9 Front matter
YAML (most common), TOML, or JSON metadata block delimited by `---` (or `+++` for TOML) at the very top of a document. Universally supported by static-site generators (Jekyll, Hugo, Typora) as a way to carry title/date/tags without polluting rendered output. Notable behavior: some parsers (e.g. `vue-markdown`) explicitly **do not** parse the content of front matter at all — it's passed through as an opaque metadata blob, letting you store YAML, JSON, or anything else.

### 3.10 Table of Contents (TOC) generation
Typically driven by a `[TOC]` or `[[toc]]` marker plus **two cooperating pieces**:
1. A **heading-anchor/slugifier** plugin that adds `id="..."` to every heading (e.g. `markdown-it-anchor`)
2. A **TOC-builder** plugin that walks the heading tree and emits nested `<ul>` links (e.g. `markdown-it-table-of-contents`, `remark-toc`)
These are separate concerns — a renderer needs *both* for the TOC links to actually go anywhere. Source: npmjs.com/package/markdown-it-table-of-contents

---

## 4. Renderer / Parser Implementations Landscape

### 4.1 JavaScript ecosystem (browser & Node)

| Library | Architecture | Best for | ~Weekly npm downloads (2026) |
|---|---|---|---|
| **markdown-it** | Rule-based pipeline, deeply pluggable | Highest CommonMark spec fidelity + huge plugin ecosystem (KaTeX, containers, anchors, TOC, etc.) | ~20M |
| **marked** | Single-pass, minimal | Raw speed, simplicity, GFM built in | ~15M |
| **remark** (unified/rehype ecosystem) | AST-based (mdast), composable transform pipeline | Linting, complex content pipelines, static site generators, 300+ plugins | ~8M |
| **showdown** | Regex-based, older lineage | Simple conversion, small footprint, less spec-strict | lower |

Sources: npm-compare.com (multiple side-by-side pages for markdown-it/marked/remark/showdown), pkgpulse.com/guides/best-markdown-parsing-libraries-2026, pkgpulse.com/guides/marked-vs-remark-vs-markdown-it-parsers-2026

**Practical takeaway repeated across these sources:** *marked* for speed/simplicity, *markdown-it* for spec-compliance + plugins, *remark* when you need to programmatically transform/lint Markdown as a syntax tree rather than just render it to HTML.

### 4.2 Other languages
- **C**: `cmark` / `cmark-gfm` — the actual reference implementation GitHub itself uses. github.com/commonmark/cmark
- **Python**: `markdown` (Python-Markdown, extension-based), `markdown-it-py` (pure-Python port of markdown-it, "high speed and pluggable"), `mistletoe` ("fastest, extensible implementation in pure Python"), `Marko` (extensibility-focused)
- **PHP**: `league/commonmark` — 100% CommonMark-compliant, ships a `GithubFlavoredMarkdownConverter`, huge extension registry (emoji, superscript/subscript, YouTube embeds, lazy image loading, `<mark>` highlighting)
- **Ruby**: historically `redcarpet` (now largely unmaintained, with known unfixed list-parsing bugs — see §5), superseded in Jekyll/GitHub Pages by `kramdown`
- **Rust**: `pulldown-cmark` (pull-parser, very fast, basis for `femark` and others), `smart-markdown` (renders straight to ANSI terminal output)
- **Lua/TeX**: `cmark-lua`, `lunamark`, a CommonMark-for-TeX typesetting package
- **Julia**: `CommonMark.jl`

Full implementation registry (60+ projects across languages): github.com/commonmark/commonmark-spec/wiki/list-of-commonmark-implementations

### 4.3 Full document-conversion systems
- **Pandoc** — the "universal" converter; historically significant as the first Markdown parser *not* built on regex substitution. Converts Markdown ⇄ dozens of formats (LaTeX, DOCX, EPUB, RST, etc.), not just to HTML.

---

## 5. Known Pitfalls, Edge Cases & Cross-Renderer Inconsistencies

This is the section forums and issue trackers spend the most time on. A "best" renderer should have explicit, tested behavior for each of these — most implementations get at least one wrong.

### 5.1 List numbering
- **Only the first number in an ordered list matters.** `5. a` / `3. b` / `9. c` renders as a sequential list starting at 5 in CommonMark-conformant renderers — this trips up nearly everyone who doesn't know it.
- **"Lazy numbering"** (writing `1.` for every item) is valid CommonMark and lets you reorder items without renumbering.
- **Reddit is a notable holdout**: its renderer ignores the `start` attribute entirely and always begins at 1, unlike GitHub, GitLab, VS Code, Obsidian, and Pandoc, which all honor it.
- **Marker-style changes start a new list**: switching from `-` to `*`, or from `.` to `)`, is (per spec) treated as ending the old list and starting a new one.
Source: macmdviewer.com/blog/markdown-ordered-list

### 5.2 Nested lists + code blocks — a real, still-open-in-places bug class
A code block nested inside a list item, followed by another list item at the same nested level, is a documented landmine: GitLab has a **long-standing filed bug** (gitlab.com/gitlab-org/gitlab-foss/issues/41884) where the list item *after* a nested code block gets misinterpreted as part of the code block itself, breaking the list. The reporter verified the same input renders correctly on both GitHub and the official CommonMark dingus — meaning this is a renderer-specific parsing bug, not a spec ambiguity. **Lesson for evaluating a renderer: always test "code block sandwiched between list items at the same indentation level."**

### 5.3 Indentation thresholds
- 4-space indent is meaningful (indented code blocks) and is also the informal "safe" indent depth for nested list content across the widest range of renderers.
- Under-indenting nested list items **flattens them to the top level**; unindented block content between list items can **terminate the list entirely**, restarting numbering at the next marker.
Source: markdowntools.io/syntax/lists

### 5.4 Emphasis parsing corner cases
The `**`/`*`/`_`/`__` delimiter-matching algorithm is the single most litigated part of CommonMark. Known gotchas:
- `**foo*bar***` → `<em>foo<em>bar</em></em>`... actually resolves per the "multiple of 3" rule to avoid ambiguous flanking — not the naive first-guess parse. See talk.commonmark.org/t/i-dont-understand-how-emphasis-is-parsed/3866 for a live walkthrough of a real implementer hitting this.
- **CJK / agglutinative-language edge case**: `foo**[bar](#)**baz` fails to parse the emphasis as expected in some implementations because "internal" delimiter runs (not surrounded by whitespace) interact awkwardly with link/image delimiters — filed as a spec-adjacent bug affecting Japanese text: github.com/commonmark/commonmark-spec/issues/488
- Single-tilde subscript (`~sub~`) vs. double-tilde strikethrough (`~~sub~~`) — visually similar, semantically opposite, a very commonly cited mixup.

### 5.5 Reddit's Markdown dialect specifically
Reddit runs a customized Markdown variant with its own quirks: bolding text adjacent to punctuation/emoji without a space can silently fail to close; ordered-list `start` values are ignored; behavior differs between new Reddit, old Reddit, and mobile apps. A dedicated up-to-date field guide: linkeddit.com/blog/reddit-formatting-guide-2026

### 5.6 Surface-dependent feature availability (the "it worked in the README but not the Wiki" problem)
Even within a single platform (GitHub), the *same* Markdown source can render differently depending on where it's pasted: task lists are interactive in Issues/PRs but plain checkboxes in READMEs; alerts (`> [!NOTE]`) style properly in READMEs but fall back to plain blockquote text in Wikis. **Any renderer comparison/benchmark should specify which surface it tested**, not just "GitHub Markdown" as a monolith. Source: blog.markdowntools.com/posts/markdown-for-github-complete-workflow-guide

---

## 6. Security — Non-Negotiable for Any Renderer of Untrusted Input

Markdown-to-HTML conversion is fundamentally an HTML-generation step, and CommonMark **explicitly allows raw inline/block HTML to pass through** — meaning a naive renderer is an XSS vector by default the moment it touches user-supplied content.

### 6.1 Core principle
> **Sanitize the rendered HTML output, not the Markdown input.** Restricting Markdown syntax alone (e.g. "no raw HTML allowed") is *not* a sufficient substitute for output sanitization, because some XSS vectors only manifest after parsing (e.g. via link/image URL schemes like `javascript:` or `data:`).
Source: pkgpulse.com/guides/marked-vs-remark-vs-markdown-it-parsers-2026; corroborated by python-markdown.github.io/sanitization ("Python-Markdown does not sanitize its own output — that's on you")

### 6.2 The standard toolchain
- **DOMPurify** (github.com/cure53/dompurify) — the community-standard DOM-based sanitizer; works in-browser and server-side via `jsdom`. Critical rule: **never modify HTML after sanitizing it** — any post-sanitization mutation can reintroduce a vulnerability.
- **rehype-sanitize** — allowlist-schema sanitizer for the unified/rehype (remark) ecosystem; GitHub publishes its own sanitization schema that's commonly reused.
- **rehype-harden** — a newer companion that restricts allowed URL protocols/domains for links and images specifically (useful for blocking `javascript:`/exotic custom-protocol payloads) — notably surfaced in the context of **AI-generated Markdown**, where prompt-injection-style content is a live threat model (streamdown.ai/docs/security).
- GFM's own **tag filter** extension (denylisting `script`, `iframe`, `style`, `xmp`, etc.) is a parser-level mitigation but should be treated as defense-in-depth, not a substitute for the sanitizer step.

### 6.3 Framework-specific guidance
- React: never feed unsanitized Markdown-derived HTML into `dangerouslySetInnerHTML`. Libraries like `react-markdown` render to actual React elements (avoiding the raw-HTML-string sink entirely) unless you explicitly opt into `rehype-raw`, in which case DOMPurify + a strict CSP is the recommended pairing.
- Also force `rel="noopener noreferrer"` (and often `target="_blank"`) on renderer-generated external links, and validate URL schemes are restricted to `http/https/mailto` unless you have a specific reason to allow more.
Sources: strapi.io/blog/react-markdown-complete-guide-security-styling, hackerone.com/blog/secure-markdown-rendering-react-balancing-flexibility-and-safety, oneuptime.com (React XSS prevention guide, Jan 2026)

---

## 7. A Practical Checklist — "Does This Renderer Actually Do The Job?"

Use this as an evaluation rubric.

**Tier 1 — Table stakes (must pass essentially all ~600+ CommonMark conformance tests)**
- [ ] Headings (ATX + Setext), thematic breaks, blockquotes with lazy continuation
- [ ] Fenced + indented code blocks, correct info-string handling
- [ ] Correct emphasis/strong delimiter-run resolution (including the "multiple of 3" rule)
- [ ] Correct list numbering (`start` honored, marker-change starts new list, lazy numbering works)
- [ ] Reference-style, inline, shortcut, and collapsed links/images
- [ ] Raw HTML block/inline pass-through per the 7 HTML-block-type rules

**Tier 2 — GFM baseline**
- [ ] Tables with column alignment
- [ ] Task lists (with sane whitespace tolerance: `- [ ]`, `- [x]`, `- [X]`)
- [ ] Strikethrough (`~~text~~`, distinct from single-tilde subscript if both are supported)
- [ ] Autolinking of bare URLs/emails
- [ ] HTML tag filter applied when raw HTML is enabled

**Tier 3 — Expected in a serious docs/technical tool**
- [ ] Footnotes
- [ ] Syntax-highlighted fenced code (language-aware)
- [ ] Math (`$...$` / `$$...$$`) via KaTeX and/or MathJax
- [ ] Mermaid (or equivalent) diagram fences
- [ ] Callouts/admonitions (ideally the gracefully-degrading blockquote-alert syntax)
- [ ] Front matter parsing (opaque pass-through, not misrendered as body content)
- [ ] Heading anchors + TOC generation
- [ ] Definition lists, attribute lists (nice-to-have, common in doc generators)

**Tier 4 — Security & robustness (non-negotiable if input is untrusted)**
- [ ] HTML output is sanitized post-render (DOMPurify/rehype-sanitize or equivalent), not just at the Markdown-syntax level
- [ ] Dangerous URL schemes (`javascript:`, unexpected `data:`) blocked on links/images
- [ ] No post-sanitization DOM mutation in the render pipeline
- [ ] Tested against the specific nested-list/code-block and Reddit-style edge cases in §5, not just the happy path

---

## 8. Source Index (for further reading)

**Specs & official docs**
- CommonMark spec repo — github.com/commonmark/commonmark-spec
- CommonMark spec text — github.com/commonmark/commonmark-spec/blob/master/spec.txt
- CommonMark dingus (live tester) — spec.commonmark.org/dingus
- CommonMark talk forum — talk.commonmark.org
- GitHub Flavored Markdown spec — github.github.com/gfm
- Mermaid math config docs — mermaid.js.org/config/math.html
- Python-Markdown extension docs — python-markdown.github.io/extensions
- Attribute Lists spec — python-markdown.github.io/extensions/attr_list
- Footnotes spec — python-markdown.github.io/extensions/footnotes
- Python-Markdown sanitization guidance — python-markdown.github.io/sanitization
- DOMPurify — github.com/cure53/dompurify
- Streamdown security docs — streamdown.ai/docs/security

**Comparative/analysis articles**
- "CommonMark: A Formal Specification For Markdown" (Smashing Magazine) — smashingmagazine.com/2020/12/commonmark-formal-specification-markdown
- "Best Markdown Parsing Libraries for JavaScript in 2026" — pkgpulse.com/guides/best-markdown-parsing-libraries-2026
- "marked vs remark vs markdown-it 2026" — pkgpulse.com/guides/marked-vs-remark-vs-markdown-it-parsers-2026
- "GitHub Markdown: Complete GFM Guide" — macmdviewer.com/blog/github-markdown-guide
- "Markdown for GitHub: The Complete Workflow Guide" — blog.markdowntools.com/posts/markdown-for-github-complete-workflow-guide
- "Beyond GFM: Highlight, Subscript, Superscript & Emoji" — meshworld.in/blog/web-dev/markdown/extended-syntax
- "Markdown Ordered List: Syntax, Nesting & Numbering Guide" — macmdviewer.com/blog/markdown-ordered-list
- "Reddit Formatting Guide 2026" — linkeddit.com/blog/reddit-formatting-guide-2026
- Secure React Markdown rendering — strapi.io/blog/react-markdown-complete-guide-security-styling and hackerone.com/blog/secure-markdown-rendering-react-balancing-flexibility-and-safety

**Forum / issue-tracker discussions (real edge cases in the wild)**
- Emphasis parsing confusion — talk.commonmark.org/t/i-dont-understand-how-emphasis-is-parsed/3866
- Emphasis + CJK/link interaction bug — github.com/commonmark/commonmark-spec/issues/488
- Nested list + code block rendering bug (GitLab) — gitlab.com/gitlab-org/gitlab-foss/issues/41884
- Redcarpet list-parsing bugs discussion — lists.openstreetmap.org/pipermail/rails-dev/2019-January/014934.html
- List of all known CommonMark implementations — github.com/commonmark/commonmark-spec/wiki/list-of-commonmark-implementations

---

*Note on scope: some of the above sources (dated into 2026) describe fast-moving product behavior — GitHub's renderer feature set, download-count snapshots, and individual tool docs in particular can shift after this compilation. Spec-level material (CommonMark, formal GFM) is comparatively stable and the more durable reference.*
