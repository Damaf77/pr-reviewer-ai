import os

import httpx
import streamlit as st
from dotenv import load_dotenv

load_dotenv()

api_base_url = os.getenv("API_BASE_URL", "http://127.0.0.1:8000").rstrip("/")
api_key = os.getenv("APP_API_KEY", "")
headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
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
                headers=headers,
                timeout=10.0,
            )
        except httpx.HTTPError:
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
                    job = response.json()
                except ValueError:
                    st.error("API mengembalikan respons yang tidak dapat dibaca.")
                else:
                    st.session_state["review_id"] = job["review_id"]
                    st.session_state["review_status"] = job["status"]
                    st.session_state["review_result"] = None
                    st.session_state["review_error"] = None


def render_result(result: dict[str, object]) -> None:
    st.subheader("Hasil review")
    st.write(result["summary"])
    findings = result["findings"]
    if not findings:
        st.success("Tidak ditemukan masalah konkret pada diff ini.")
        return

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


@st.fragment(run_every="2s")
def render_review_job() -> None:
    review_id = st.session_state.get("review_id")
    if not review_id:
        return

    status_text = st.session_state.get("review_status", "queued")
    if status_text in {"queued", "running"}:
        try:
            response = httpx.get(
                f"{api_base_url}/reviews/{review_id}",
                headers=headers,
                timeout=5.0,
            )
            response.raise_for_status()
            job = response.json()
        except httpx.HTTPError:
            st.warning("Status review belum dapat diperiksa. Mencoba kembali...")
            return
        except ValueError:
            st.error("API mengembalikan status review yang tidak dapat dibaca.")
            return

        status_text = job["status"]
        st.session_state["review_status"] = status_text
        if status_text == "completed":
            st.session_state["review_result"] = job["result"]
        elif status_text == "failed":
            st.session_state["review_error"] = job["error"]

    if status_text == "queued":
        st.info("Review masuk antrean, menunggu worker...")
    elif status_text == "running":
        st.info("Review sedang diproses...")
    elif status_text == "failed":
        st.error(st.session_state.get("review_error") or "Review gagal diproses.")
    elif status_text == "completed":
        result = st.session_state.get("review_result")
        if result is not None:
            render_result(result)


render_review_job()

with st.expander("Konfigurasi dan privasi"):
    st.write(
        "Isi AI_API_KEY di file .env untuk mengaktifkan review. "
        "Kunci hanya digunakan oleh backend dan tidak ditampilkan di antarmuka. "
        "Periksa kebijakan penyedia AI terkait pemrosesan kode sebelum mengirim diff."
    )
