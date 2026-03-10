import streamlit as st
import requests
import time
import pandas as pd
import concurrent.futures

# ==========================================
# 1. 页面配置 & 灵动 CSS (含宽间距优化)
# ==========================================
st.set_page_config(
    page_title="AI Key 批量质检终端",
    page_icon="⚡",
    layout="wide",
    initial_sidebar_state="expanded"
)

# 注入 CSS：保留了你喜欢的灵动 Tab 和宽间距
st.markdown("""
    <style>
    .stApp { font-family: 'Inter', sans-serif; }
    
    /* 标题样式 */
    h1 {
        background: -webkit-linear-gradient(45deg, #4F46E5, #06B6D4);
        -webkit-background-clip: text;
        -webkit-text-fill-color: transparent;
        padding-bottom: 10px;
    }
    
    /* --- Tab 样式优化 (灵动+宽间距) --- */
    .stTabs [data-baseweb="tab-list"] {
        background-color: #f8fafc;
        padding: 8px;
        border-radius: 12px;
        gap: 12px;
    }
    .stTabs [data-baseweb="tab"] {
        height: 48px;
        padding: 0 32px !important; /* 宽间距核心 */
        border-radius: 8px;
        border: none;
        background-color: transparent;
        color: #64748b;
        font-weight: 600;
        font-size: 15px;
        transition: all 0.2s ease-in-out;
    }
    .stTabs [data-baseweb="tab"]:hover {
        background-color: #e2e8f0;
        color: #334155;
    }
    .stTabs [aria-selected="true"] {
        background-color: #ffffff !important;
        box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.1);
        color: #2563eb !important;
        transform: translateY(-1px);
    }
    .stTabs [data-baseweb="tab-highlight"] { display: none; }
    
    /* 输入框优化 */
    .stTextArea textarea {
        border-radius: 8px;
        font-family: 'JetBrains Mono', monospace;
        font-size: 13px;
    }
    </style>
""", unsafe_allow_html=True)

# ==========================================
# 2. 核心功能逻辑
# ==========================================

# 回调函数：用于清空输入框
def clear_text(key_name):
    st.session_state[key_name] = ""

def check_key(provider, api_key):
    start_time = time.time()
    # 默认结果
    result = {
        "key_display": f"{api_key[:8]}...{api_key[-4:]}" if len(api_key) > 12 else api_key,
        "full_key": api_key,
        "status_icon": "⏳", # 用于表格显示图标
        "status_text": "Checking",
        "latency": 0,
        "model_count": 0,
        "tier_tag": "-"
    }

    try:
        # --- OpenAI ---
        if provider == "openai":
            resp = requests.get("https://api.openai.com/v1/models", headers={"Authorization": f"Bearer {api_key}"}, timeout=10)
            if resp.status_code == 200:
                models = [m["id"] for m in resp.json().get("data", [])]
                has_gpt4 = any("gpt-5.4" in m for m in models)
                result.update({
                    "status_icon": "✅",
                    "status_text": "正常",
                    "model_count": len(models),
                    "tier_tag": "GPT-5.4" if has_gpt4 else "GPT-5"
                })
            else:
                result.update({"status_icon": "❌", "status_text": f"Error {resp.status_code}"})

        # --- Claude ---
        elif provider == "claude":
            resp = requests.post(
                "https://api.anthropic.com/v1/messages",
                headers={"x-api-key": api_key, "anthropic-version": "2023-06-01", "content-type": "application/json"},
                json={"model": "claude-opus-4-6", "max_tokens": 1, "messages": [{"role": "user", "content": "hi"}]},
                timeout=10
            )
            if resp.status_code == 200:
                result.update({"status_icon": "✅", "status_text": "激活", "model_count": 1, "tier_tag": "Active"})
            else:
                err = resp.json().get('error', {}).get('message', 'Error')
                result.update({"status_icon": "❌", "status_text": f"{err[:10]}..."})

        # --- Grok ---
        elif provider == "grok":
            resp = requests.get("https://api.x.ai/v1/models", headers={"Authorization": f"Bearer {api_key}"}, timeout=10)
            if resp.status_code == 200:
                models = [m["id"] for m in resp.json().get("data", [])]
                has_grok2 = any("grok-4" in m for m in models)
                result.update({
                    "status_icon": "✅",
                    "status_text": "正常",
                    "model_count": len(models),
                    "tier_tag": "Grok-4" if has_grok2 else "Standard"
                })
            else:
                result.update({"status_icon": "❌", "status_text": f"Error {resp.status_code}"})

        # --- Gemini ---
        elif provider == "gemini":
            resp = requests.get(f"https://generativelanguage.googleapis.com/v1beta/models?key={api_key}", timeout=10)
            if resp.status_code == 200:
                models = [m["name"] for m in resp.json().get("models", [])]
                has_pro = any("gemini-2.5-pro" in m for m in models)
                result.update({
                    "status_icon": "✅",
                    "status_text": "正常",
                    "model_count": len(models),
                    "tier_tag": "2.5 Pro" if has_pro else "Standard"
                })
            else:
                result.update({"status_icon": "❌", "status_text": f"Error {resp.status_code}"})

    except Exception:
        result.update({"status_icon": "🚫", "status_text": "Timeout"})
    
    result["latency"] = int((time.time() - start_time) * 1000)
    return result

# ==========================================
# 3. 渲染逻辑 (UI)
# ==========================================
def render_dashboard(provider_name, provider_code, icon):
    # 为每个 Tab 定义唯一的 Session Key
    input_key_name = f"input_area_{provider_code}"

    # --- 输入区 ---
    with st.container(border=True):
        st.subheader(f"{icon} {provider_name} 批量导入")
        
        # 文本框绑定 Session State
        txt = st.text_area(
            label="Input Hidden",
            label_visibility="collapsed",
            placeholder=f"sk-proj-xxxxxxxxxxxxxxxxxxxxxxxx\nsk-proj-yyyyyyyyyyyyyyyyyyyyyyyy",
            height=120,
            key=input_key_name 
        )
        
        col_run, col_clear, _ = st.columns([1.5, 1, 4])
        with col_run:
            run = st.button("🚀 开始全量扫描", key=f"btn_run_{provider_code}", type="primary", use_container_width=True)
        with col_clear:
            # 修复 1: 使用回调函数清空，并指定 args 参数
            st.button("🗑️ 清空", key=f"btn_clr_{provider_code}", use_container_width=True, on_click=clear_text, args=[input_key_name])

    # --- 逻辑处理 ---
    if run and txt:
        keys = list(set([k.strip() for k in txt.split('\n') if k.strip()]))
        
        if not keys:
            st.warning("⚠️ 请输入有效的 Key")
            return

        with st.status(f"正在扫描 {len(keys)} 个 Key...", expanded=True) as status:
            results = []
            progress = st.progress(0)
            with concurrent.futures.ThreadPoolExecutor(max_workers=10) as executor:
                futures = {executor.submit(check_key, provider_code, k): k for k in keys}
                for i, future in enumerate(concurrent.futures.as_completed(futures)):
                    results.append(future.result())
                    progress.progress((i + 1) / len(keys))
            status.update(label=f"扫描完成！耗时: {sum([r['latency'] for r in results])//1000}s", state="complete", expanded=False)

        # --- 结果展示 ---
        st.divider()
        df = pd.DataFrame(results)
        
        # 合并图标和状态文字，解决老版本不支持 StatusColumn 的问题
        df["final_status"] = df["status_icon"] + " " + df["status_text"]

        valid_count = len(df[df['status_icon'] == '✅'])
        avg_lat = int(df['latency'].mean()) if not df.empty else 0
        
        m1, m2, m3, m4 = st.columns(4)
        m1.metric("总输入", len(keys))
        m2.metric("有效存活", valid_count, delta=f"{(valid_count/len(keys)*100):.0f}%" if len(keys)>0 else "-")
        m3.metric("高阶权限", len(df[df['tier_tag'] != 'Standard']) if 'tier_tag' in df else 0, delta="Premium")
        m4.metric("平均延迟", f"{avg_lat} ms")

        st.subheader("📊 详细检测报告")
        
        # 修复 2: 使用通用的 TextColumn，移除 StatusColumn 以兼容旧版本
        st.dataframe(
            df[["key_display", "final_status", "latency", "tier_tag", "model_count"]],
            use_container_width=True,
            hide_index=True,
            height=400,
            column_config={
                "key_display": st.column_config.TextColumn("API Key (脱敏)", width="medium"),
                "final_status": st.column_config.TextColumn("状态", width="small"), # 这里改回了普通文本列，100% 不会报错
                "latency": st.column_config.ProgressColumn("延迟 (ms)", format="%d ms", min_value=0, max_value=2000),
                "tier_tag": st.column_config.TextColumn("权限/等级", width="small"),
                "model_count": st.column_config.NumberColumn("模型数", format="%d 个")
            }
        )
        
        st.download_button(
            label="📥 导出 CSV",
            data=df.to_csv(index=False).encode('utf-8'),
            file_name=f"{provider_code}_report.csv",
            mime="text/csv"
        )

# ==========================================
# 4. 主程序入口
# ==========================================
st.title("⚡ AI API 批量质检终端")

# 增加 Emoji 图标，配合灵动 UI
tab_names = ["🟢 OpenAI", "🟠 Claude", "⚫ Grok", "🔵 Gemini"]
tabs = st.tabs(tab_names)

configs = [
    {"name": "OpenAI", "code": "openai", "icon": "🟢"},
    {"name": "Claude", "code": "claude", "icon": "🟠"},
    {"name": "Grok", "code": "grok", "icon": "⚫"},
    {"name": "Gemini", "code": "gemini", "icon": "🔵"},
]

for i, tab in enumerate(tabs):
    with tab:
        render_dashboard(configs[i]["name"], configs[i]["code"], configs[i]["icon"])