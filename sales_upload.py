from io import BytesIO

import streamlit as st


def clear_sales_file():
    st.session_state.pop("sales_file", None)
    for key in ("peer_profile", "peer_result", "selected_peer", "peer_choice"):
        st.session_state.pop(key, None)


def save_sales_file():
    upload = st.session_state.get("_sales_uploader")
    clear_sales_file()
    if upload is not None:
        st.session_state["sales_file"] = (upload.name, upload.getvalue())


def save_business_context():
    st.session_state["sales_business_context"] = st.session_state["_sales_context"]


def show_sales_upload():
    upload = st.file_uploader(
        "上传销售数据", type=["csv"], key="_sales_uploader", on_change=save_sales_file
    )
    saved_file = st.session_state.get("sales_file")
    if upload is None and saved_file is not None:
        st.write(f"当前使用的销售表：{saved_file[0]}")
        st.button("移除当前销售表", on_click=clear_sales_file)

    if "_sales_context" not in st.session_state:
        st.session_state["_sales_context"] = st.session_state.get("sales_business_context", "")
    context = st.text_input(
        "业务背景（选填）",
        placeholder="例如：美国线上零售商，主要通过自营网站销售电脑配件",
        help="可以补充地区、渠道和主营商品。",
        key="_sales_context",
        on_change=save_business_context,
    )

    if saved_file is None:
        return None, context

    name, content = saved_file
    uploaded_file = BytesIO(content)
    uploaded_file.name = name
    return uploaded_file, context
