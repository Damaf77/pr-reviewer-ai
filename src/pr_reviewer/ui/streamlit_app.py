import os

import httpx
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

api_base_url = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
sample_diff = """\
diff --git a/cart.py b/cart.py
index 1234567..89abcde 100644
--- a/cart.py
+++ b/cart.py
@@ -1,2 +1,4 @@
 def item_at(items, index):
-    return items[index]
+    if index >= 0:
+        return items[index + 1]
+    return None
"""

st.set_page_config(page_title="PR Reviewer AI", page_icon="🔎")
st.title("PR Reviewer AI")
st.write("Temukan potensi bug dalam perubahan kode sebelum pull request digabungkan.")
st.caption(
    "Diff akan dikirim ke AI provider yang dikonfigurasi untuk dianalisis. "
    "Jangan kirim kode rahasia atau kredensial."
)

with st.form("review_form"):
    diff = st.text_area(
        "Pull request diff",
        value=sample_diff,
        height=320,
        help="Tempelkan diff Git yang ingin ditinjau.",
    )
    submitted = st.form_submit_button("Tinjau perubahan", type="primary")

if submitted:
    if not diff.strip():
        st.error("Masukkan diff sebelum meminta review.")
    else:
        try:
            response = httpx.post(
                f"{api_base_url}/reviews",
                json={"diff": diff},
                timeout=55.0,
            )
        except httpx.TimeoutException:
            st.error("Permintaan ke API melewati batas waktu. Silakan coba lagi.")
        except httpx.RequestError:
            st.error("API tidak dapat dihubungi. Pastikan server FastAPI sedang berjalan.")
        else:
            if response.is_error:
                try:
                    detail = response.json().get("detail", "Review gagal diproses.")
                except (ValueError, AttributeError):
                    detail = "Review gagal diproses. Periksa log API untuk detail."
                st.error(detail)
            else:
                try:
                    st.session_state["review_result"] = response.json()
                except ValueError:
                    st.error("API mengembalikan respons yang tidak dapat dibaca.")

if "review_result" in st.session_state:
    result = st.session_state["review_result"]
    st.subheader("Hasil review")
    st.write(result["summary"])
    findings = result["findings"]
    if not findings:
        st.success("Tidak ditemukan masalah konkret pada diff ini.")
    else:
        st.caption(f"{len(findings)} temuan")
        for finding in findings:
            location = finding["file_path"]
            if finding["line"] is not None:
                location = f"{location}:{finding['line']}"
            with st.container(border=True):
                st.markdown(f"**{finding['severity'].upper()} — {finding['title']}**")
                st.caption(location)
                st.write(finding["explanation"])
                st.markdown(f"**Saran:** {finding['suggestion']}")

with st.expander("Konfigurasi dan privasi"):
    st.write(
        "Isi AI_API_KEY di file .env untuk mengaktifkan review. "
        "Kunci hanya digunakan oleh backend dan tidak ditampilkan di antarmuka. "
        "Periksa kebijakan penyedia AI terkait pemrosesan kode sebelum mengirim diff."
    )
