diff --git a/pdf_delta.py b/pdf_delta.py
index a5c497ae3ec5e517287309fee11d7c4e4b886f31..693ac528685620d75d51816031be2792fdc8ca6f 100644
--- a/pdf_delta.py
+++ b/pdf_delta.py
@@ -1,119 +1,157 @@
-import os, re, fitz, difflib
+import os, re, difflib
 from typing import List, Dict, Tuple
 
+try:
+    import fitz  # type: ignore
+except ImportError as exc:  # pragma: no cover - exercised via runtime usage
+    fitz = None  # type: ignore
+    _FITZ_IMPORT_ERROR = exc
+else:
+    _FITZ_IMPORT_ERROR = None
+
 def normalize_text(s: str) -> str:
     if not s:
         return ""
     s = s.replace("\u00A0", " ")
     s = re.sub(r"\s+", " ", s)
     s = re.sub(r"utm_[a-z]+=.*?(?=[\s&]|$)", "", s, flags=re.IGNORECASE)
     return s.strip()
 
+
+def format_snippet(text: str, limit: int) -> str:
+    """Normalize snippet text and limit its length for Markdown tables."""
+    text = normalize_text(text)
+    if limit and len(text) > limit:
+        text = text[: max(0, limit - 1)].rstrip() + "…"
+    return text
+
 def extract_page_text(page) -> str:
     text = page.get_text("text") or ""
     text = normalize_text(text)
     if len(text) > 25:
         return text
 
     blocks = page.get_text("blocks") or []
     blocktxt = " ".join([blk[4] for blk in blocks])
     blocktxt = normalize_text(blocktxt)
     if len(blocktxt) > 25:
         return blocktxt
 
     raw = page.get_text("raw") or ""
     raw = normalize_text(raw)
     if len(raw) > 10:
         return raw
 
     print(f"[WARN] Empty or unreadable page: index={page.number}")
     return ""
 
+def _require_fitz():
+    if fitz is None:
+        raise RuntimeError(
+            "PyMuPDF (the 'fitz' module) is required to extract text from PDFs. "
+            "Install it with 'pip install PyMuPDF' in an environment with internet access."
+        ) from _FITZ_IMPORT_ERROR
+
+
 def extract_text_per_page(pdf_path: str) -> List[str]:
+    _require_fitz()
     doc = fitz.open(pdf_path)
     texts = [extract_page_text(page) for page in doc]
     doc.close()
     return texts
 
 def extract_page_id(text: str, page_index: int) -> str:
     m = re.search(r"Id\s*:\s*(\d+)", text[:200], re.IGNORECASE)
     if m:
         return m.group(1)
     return f"__page_{page_index + 1}"
 
 def build_page_map(texts: List[str]) -> Dict[str, str]:
     page_map = {}
     counts = {}
     for idx, t in enumerate(texts):
         base_id = extract_page_id(t, idx)
         counts[base_id] = counts.get(base_id, 0) + 1
         key = base_id if counts[base_id] == 1 else f"{base_id}#{counts[base_id]}"
         page_map[key] = t
     return page_map
 
 def diff_snippets(a: str, b: str, context=50) -> List[Tuple[str, str]]:
     seq = difflib.SequenceMatcher(None, a, b)
     changes = []
     for tag, i1, i2, j1, j2 in seq.get_opcodes():
         if tag != "equal":
             orig = a[max(0, i1-context):i2+context]
             rev = b[max(0, j1-context):j2+context]
             changes.append((normalize_text(orig), normalize_text(rev)))
     return changes
 
 def run_pdf_delta_auto(path_a: str, path_b: str, snippet_chars=200) -> str:
     texts_a = extract_text_per_page(path_a)
     texts_b = extract_text_per_page(path_b)
 
     map_a = build_page_map(texts_a)
     map_b = build_page_map(texts_b)
 
     keys = sorted(set(map_a.keys()) | set(map_b.keys()))
     additions = removals = modifications = 0
     rows = []
 
     for k in keys:
         a = map_a.get(k)
         b = map_b.get(k)
 
         if a and not b:
             removals += 1
-            rows.append((k, "Removed", k, a[:snippet_chars], ""))
+            rows.append((k, "Removed", k, format_snippet(a, snippet_chars), ""))
         elif b and not a:
             additions += 1
-            rows.append((k, "Added", k, "", b[:snippet_chars]))
+            rows.append((k, "Added", k, "", format_snippet(b, snippet_chars)))
         else:
             if a != b:
                 modifications += 1
                 diffs = diff_snippets(a, b, context=snippet_chars//2)
                 for orig_snip, rev_snip in diffs:
-                    rows.append((k, "Modified", k, orig_snip, rev_snip))
+                    rows.append(
+                        (
+                            k,
+                            "Modified",
+                            k,
+                            format_snippet(orig_snip, snippet_chars),
+                            format_snippet(rev_snip, snippet_chars),
+                        )
+                    )
 
     # Count email mentions
     total_emails = sum("email" in (orig + rev).lower() for _, _, _, orig, rev in rows)
 
     md = []
     md.append("# Summary")
     md.append(f"Total Additions: {additions}")
     md.append(f"Total Removals: {removals}")
     md.append(f"Total Modifications: {modifications}")
     md.append(f"Estimated Total Emails Mentioned: {total_emails}\n")
 
     md.append("# Detailed Changes")
     md.append("| Change ID | Type | Page ID | Original Snippet | Revised Snippet |")
     md.append("|-----------|------|---------|------------------|-----------------|")
 
     for cid, typ, page_id, orig, rev in rows:
-        orig = orig.replace("|", "\|")
-        rev = rev.replace("|", "\|")
+        orig = orig.replace("|", r"\|")
+        rev = rev.replace("|", r"\|")
         md.append(f"| {cid} | {typ} | {page_id} | {orig} | {rev} |")
 
     return "\n".join(md)
 
 if __name__ == "__main__":
     import sys
+
     if len(sys.argv) != 3:
         print("Usage: python pdf_delta_advanced.py original.pdf revised.pdf")
         sys.exit(1)
 
-    print(run_pdf_delta_auto(sys.argv[1], sys.argv[2]))
+    try:
+        print(run_pdf_delta_auto(sys.argv[1], sys.argv[2]))
+    except RuntimeError as exc:
+        print(f"Error: {exc}")
+        sys.exit(2)
