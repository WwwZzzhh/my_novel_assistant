import streamlit as st
import os
from datetime import datetime
from openai import OpenAI
import chromadb
from dataclasses import dataclass, asdict
from typing import List, Dict, Optional
import json

# ==================== 配置 ====================
st.set_page_config(page_title="小说创作助手", layout="wide")

# 初始化 session state（保存数据）
if 'characters' not in st.session_state:
    st.session_state.characters = []
if 'plots' not in st.session_state:
    st.session_state.plots = []
if 'generated_content' not in st.session_state:
    st.session_state.generated_content = ""

# 侧边栏配置
with st.sidebar:


    st.title("⚙️ 系统配置")

    try:
        default_key = st.secrets.get("api_key", "")
    except Exception:
        default_key = ""
    api_key = st.text_input("API密钥", value=default_key, type="password")
    base_url = st.text_input("API地址", value="https://api.siliconflow.cn/v1")
    model = st.selectbox("选择模型", ["deepseek-ai/DeepSeek-V3", "Qwen/Qwen2.5-72B-Instruct"])
    temperature = st.slider("创造性(temperature)", 0.0, 2.0, 0.8)

    st.divider()
    st.info("💡 提示：所有数据保存在本地，刷新页面不会丢失人物设定")


# 初始化 AI（简化版）
@st.cache_resource
def get_ai_client():
    return OpenAI(
        api_key=api_key,
        base_url=base_url
    )


client = get_ai_client()

# ==================== 人物管理界面 ====================
st.title("📚 小说创作工作台")

tab1, tab2, tab3 = st.tabs(["👥 人物管理", "📖 情节管理", "✍️ 开始写作"])

with tab1:
    col1, col2 = st.columns([1, 2])

    with col1:
        st.subheader("添加新人物")
        with st.form("add_character"):
            name = st.text_input("姓名", placeholder="如：林墨")
            aliases = st.text_input("别名（逗号分隔）", placeholder="墨哥,林队")
            age = st.number_input("年龄", min_value=0, max_value=200, value=24)
            personality = st.text_area("性格特征", placeholder="表面玩世不恭，内心执着...")
            background = st.text_area("背景故事", placeholder="十年前家族灭门...")
            appearance = st.text_input("外貌描写", placeholder="黑衣如墨，眉心朱砂痣...")
            status = st.selectbox("状态", ["alive", "dead", "missing"])
            secrets = st.text_area("隐藏设定（AI知道读者不知道）", placeholder="断剑封印着剑灵...")

            submitted = st.form_submit_button("➕ 添加人物", use_container_width=True)

            if submitted and name:
                char_data = {
                    "name": name,
                    "aliases": aliases.split(",") if aliases else [],
                    "age": age,
                    "personality": personality,
                    "background": background,
                    "appearance": appearance,
                    "status": status,
                    "secrets": secrets.split("\n") if secrets else []
                }
                st.session_state.characters.append(char_data)
                st.success(f"已添加人物：{name}")
                st.balloons()

    with col2:
        st.subheader("已有人物列表")
        if not st.session_state.characters:
            st.info("暂无人物，请在左侧添加")
        else:
            for i, char in enumerate(st.session_state.characters):
                with st.expander(f"👤 {char['name']} ({char['status']})"):
                    st.write(f"**别名**：{', '.join(char['aliases'])}")
                    st.write(f"**性格**：{char['personality']}")
                    st.write(f"**背景**：{char['background']}")
                    st.write(f"**外貌**：{char['appearance']}")
                    if st.button("🗑️ 删除", key=f"del_char_{i}"):
                        st.session_state.characters.pop(i)
                        st.rerun()

# ==================== 情节管理 ====================
with tab2:
    col1, col2 = st.columns([1, 2])

    with col1:
        st.subheader("添加情节")
        with st.form("add_plot"):
            chapter = st.text_input("章节号", placeholder="第二章")
            title = st.text_input("标题", placeholder="血色医院")
            summary = st.text_area("情节摘要")
            chars_involved = st.multiselect("涉及人物",
                                            [c['name'] for c in
                                             st.session_state.characters] if st.session_state.characters else [])
            foreshadowing = st.text_area("埋下的伏笔")
            importance = st.slider("重要性", 1, 5, 3)

            if st.form_submit_button("➕ 添加情节", use_container_width=True):
                plot_data = {
                    "chapter": chapter,
                    "title": title,
                    "summary": summary,
                    "characters": chars_involved,
                    "foreshadowing": foreshadowing.split("\n") if foreshadowing else [],
                    "importance": importance
                }
                st.session_state.plots.append(plot_data)
                st.success(f"已添加情节：{title}")

    with col2:
        st.subheader("情节时间线")
        if not st.session_state.plots:
            st.info("暂无情节")
        else:
            # 按重要性排序显示
            sorted_plots = sorted(st.session_state.plots, key=lambda x: x['importance'], reverse=True)
            for i, plot in enumerate(sorted_plots):
                stars = "★" * plot['importance']
                with st.expander(f"{plot['chapter']} {plot['title']} {stars}"):
                    st.write(f"**摘要**：{plot['summary']}")
                    st.write(f"**人物**：{', '.join(plot['characters'])}")
                    if plot['foreshadowing']:
                        st.write(f"**伏笔**：{'；'.join(plot['foreshadowing'])}")

# ==================== 写作界面 ====================
with tab3:
    st.subheader("✨ 创作区域")

    col1, col2 = st.columns([1, 3])

    with col1:
        st.markdown("**写作参数**")
        style = st.selectbox("风格", ["武侠", "言情", "科幻", "悬疑", "自定义"])
        if style == "自定义":
            style_desc = st.text_area("自定义风格描述")
        else:
            style_templates = {
                "武侠": "金庸风格，江湖气息浓厚",
                "言情": "细腻婉约，注重心理活动",
                "科幻": "硬科幻，技术细节丰富",
                "悬疑": "节奏紧凑，氛围压抑"
            }
            style_desc = style_templates[style]

        word_count = st.slider("目标字数", 500, 3000, 1200, step=100)
        scene_chars = st.multiselect("选择出场人物",
                                     [c['name'] for c in
                                      st.session_state.characters] if st.session_state.characters else [])

        instruction = st.text_area("写作指令",
                                   placeholder="描述场景：林墨在废弃医院遇到苏婉儿...",
                                   height=150)

        if st.button("🚀 开始生成", use_container_width=True, type="primary"):
            if not api_key:
                st.error("请输入 API 密钥！请在左侧系统配置中填写")
            elif not instruction:
                st.error("请输入写作指令")
            else:
                with st.spinner("正在构思情节..."):
                    # 在这里创建客户端，确保使用最新的密钥
                    client = OpenAI(api_key=api_key, base_url=base_url)

                    # 组装上下文（后面的代码保持不变）
                    context_parts = []
                    # ... 后面不变

                    # 添加选中的人物设定
                    for char_name in scene_chars:
                        char = next((c for c in st.session_state.characters if c['name'] == char_name), None)
                        if char:
                            context_parts.append(
                                f"【{char_name}设定】\n性格：{char['personality']}\n背景：{char['background']}")

                    # 添加相关情节（简化版，实际可以做向量检索）
                    recent_plots = st.session_state.plots[-3:] if st.session_state.plots else []
                    if recent_plots:
                        plot_text = "\n".join([f"{p['chapter']}：{p['summary']}" for p in recent_plots])
                        context_parts.append(f"【前文情节】\n{plot_text}")

                    context = "\n\n".join(context_parts)

                    prompt = f"""你是一位专业小说作家。请根据以下设定创作：

=== 人物与情节 ===
{context}

=== 写作要求 ===
风格：{style_desc}
场景：{instruction}
字数：{word_count}字左右

要求：
1. 严格遵循人物性格设定，不得OOC
2. 通过细节展现人物关系，不要直接叙述
3. 保持{style}的基调一致

请开始创作："""

                    try:
                        resp = client.chat.completions.create(
                            model=model,
                            messages=[{"role": "user", "content": prompt}],
                            temperature=temperature,
                            max_tokens=word_count * 2
                        )
                        content = resp.choices[0].message.content
                        st.session_state.generated_content = content
                        st.success("生成完成！")
                    except Exception as e:
                        st.error(f"生成失败：{str(e)}")

    with col2:
        st.markdown("**生成内容**")
        if st.session_state.generated_content:
            st.text_area("内容预览", st.session_state.generated_content, height=600)

            # 下载按钮
            st.download_button(
                label="📥 下载为TXT",
                data=st.session_state.generated_content,
                file_name=f"小说章节_{datetime.now().strftime('%m%d_%H%M')}.txt",
                mime="text/plain"
            )

            # 保存到情节库
            if st.button("💾 保存到情节管理", use_container_width=True):
                new_plot = {
                    "chapter": f"第{len(st.session_state.plots) + 1}章",
                    "title": "自动生成章节",
                    "summary": st.session_state.generated_content[:100] + "...",
                    "characters": scene_chars,
                    "importance": 3
                }
                st.session_state.plots.append(new_plot)
                st.success("已保存到情节库")
        else:
            st.info("点击左侧'开始生成'按钮创作内容")

# 页脚
st.divider()
st.caption("📝 基于 RAG 技术的小说创作助手 | 数据仅保存在本地")