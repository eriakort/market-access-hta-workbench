"""Shared design system: tokens, CSS and small render helpers.

Colours and type follow the "Design system" board of the redesign canvas.
Layout and styling only: no calculation depends on anything here.
"""
import streamlit as st

INK, MUTED, BORDER, TEAL, TEAL_SOFT = "#0F172A", "#5B6576", "#E3E7ED", "#0F766E", "#E6F2F1"
TONES = {  # text colour, fill colour — pairs pass WCAG AA (≥4.5:1)
    "positive": ("#166534", "#E8F5EC"),
    "caution": ("#8A4A0B", "#FDF3E7"),
    "negative": ("#991B1B", "#FDECEC"),
    "info": ("#1E40AF", "#EAF0FD"),
    "neutral": ("#334155", "#F1F4F7"),
}


_CSS = """
<style>
.stApp {{ background: #F6F7F9; }}
[data-testid="stHeader"] {{ background: transparent; }}
.block-container {{ max-width: 1180px; padding-top: 2.2rem; padding-bottom: 4rem; }}
h1, h2, h3 {{ color: #0F172A; letter-spacing: -0.01em; }}

/* Sidebar: white panel with collapsible navigation groups */
[data-testid="stSidebar"] {{ border-right: 1px solid #E3E7ED; }}
.ma-brand {{ display: flex; align-items: center; gap: 10px; padding: 2px 6px 14px; }}
.ma-brand-mark {{ width: 34px; height: 34px; border-radius: 9px; background: #0F766E; display: flex;
  align-items: center; justify-content: center; flex-shrink: 0; }}
.ma-brand-name {{ font-weight: 600; font-size: 15px; line-height: 1.2; color: #0F172A; }}
.ma-brand-sub {{ font-size: 12px; color: #5B6576; }}
/* Navigation: one collapsible expander per group, pages as buttons inside.
   Scoped to the nav container (st-key-ma_nav) so other sidebar expanders keep their look. */
.st-key-ma_nav {{ gap: 2px; }}
.st-key-ma_nav [data-testid="stExpander"] details {{ border: none; background: transparent; }}
.st-key-ma_nav [data-testid="stExpander"] summary {{ padding: 6px 10px; border-radius: 8px; background: transparent; }}
.st-key-ma_nav [data-testid="stExpander"] summary:hover {{ background: #F1F4F7; }}
.st-key-ma_nav [data-testid="stExpander"] summary p {{ font-size: 12px; font-weight: 600;
  letter-spacing: 0.08em; text-transform: uppercase; color: #5B6576; }}
.st-key-ma_nav [data-testid="stExpanderDetails"] {{ padding: 0 0 6px 0; border: none; }}
.st-key-ma_nav [data-testid="stExpanderDetails"] [data-testid="stVerticalBlock"] {{ gap: 2px; }}
.st-key-ma_nav .stButton button {{ justify-content: flex-start; text-align: left; border: none !important;
  background: transparent !important; box-shadow: none !important; padding: 7px 10px 7px 26px; min-height: 36px;
  border-radius: 8px; color: #334155 !important; }}
.st-key-ma_nav .stButton button > div, .st-key-ma_nav .stButton button [data-testid="stMarkdownContainer"] {{
  justify-content: flex-start; text-align: left; width: 100%; }}
.st-key-ma_nav .stButton button p {{ font-size: 14px; font-weight: 500; text-align: left; }}
.st-key-ma_nav .stButton button:hover {{ background: #F1F4F7 !important; color: #0F172A !important; }}
.st-key-ma_nav .stButton button:focus:not(:active) {{ border: none; box-shadow: none; }}
.st-key-ma_nav .stButton button[kind="primary"],
.st-key-ma_nav .stButton button[data-testid="stBaseButton-primary"] {{ background: #E6F2F1 !important;
  color: #0F5F58 !important; }}
.st-key-ma_nav .stButton button[kind="primary"] p,
.st-key-ma_nav .stButton button[data-testid="stBaseButton-primary"] p {{ font-weight: 600; color: #0F5F58; }}
[data-testid="stSidebar"] .st-key-ma_nav + * {{ margin-top: 14px; }}
.ma-side-note {{ font-size: 12px; color: #5B6576; line-height: 1.45; padding: 0 4px; }}

/* Page header */
.ma-eyebrow {{ font-size: 12px; font-weight: 600; letter-spacing: 0.08em; text-transform: uppercase; color: #0F766E; }}
.stMarkdown h1.ma-title, h1.ma-title {{ font-size: 32px !important; font-weight: 600; line-height: 1.15 !important;
  margin: 8px 0 8px !important; padding: 0 !important; color: #0F172A; }}
.stMarkdown h1.ma-title.ma-hero, h1.ma-title.ma-hero {{ font-size: 40px !important; line-height: 1.12 !important; }}
.ma-lead {{ font-size: 15px; line-height: 1.6; color: #475467; max-width: 720px; margin: 0; }}
.ma-header {{ display: flex; flex-wrap: wrap; justify-content: space-between; align-items: flex-end; gap: 16px;
  margin-bottom: 22px; }}
.ma-chip {{ font-size: 13px; font-weight: 500; color: #334155; background: #FFFFFF; border: 1px solid #E3E7ED;
  border-radius: 999px; padding: 6px 12px; white-space: nowrap; }}

/* Cards, KPI tiles, pills, section titles, step badges */
[data-testid="stVerticalBlockBorderWrapper"]:has(> div > [data-testid="stVerticalBlock"]) {{ background: #FFFFFF; }}
div[data-testid="stVerticalBlockBorderWrapper"] {{ border-radius: 12px; border-color: #E3E7ED; }}
[data-testid="stMetric"] {{ background: #FFFFFF; border: 1px solid #E3E7ED; border-radius: 12px; padding: 14px 18px; }}
[data-testid="stMetricLabel"] p {{ font-size: 13px; color: #5B6576; }}
[data-testid="stMetricValue"] {{ font-size: 24px; font-weight: 600; color: #0F172A; font-variant-numeric: tabular-nums; }}
[data-testid="stMetricValue"] > div, [data-testid="stMetricLabel"] div, [data-testid="stMetricLabel"] p {{
  white-space: normal !important; overflow: visible !important; text-overflow: clip !important; }}
.ma-tile {{ background: #FFFFFF; border: 1px solid #E3E7ED; border-radius: 12px; padding: 16px 18px; height: 100%;
  display: flex; flex-direction: column; gap: 4px; box-sizing: border-box; }}
.ma-tile-label {{ font-size: 13px; color: #5B6576; }}
.ma-tile-value {{ font-size: 28px; font-weight: 600; color: #0F172A; font-variant-numeric: tabular-nums; line-height: 1.2; }}
.ma-tile-note {{ font-size: 12px; color: #5B6576; }}
.ma-pill {{ display: inline-block; font-size: 12px; font-weight: 600; border-radius: 999px; padding: 3px 10px; margin: 0 6px 4px 0; }}
.ma-section {{ display: flex; align-items: center; gap: 10px; margin: 4px 0 2px; }}
.ma-section-note-row {{ font-size: 12px; color: #5B6576; margin: 0 0 10px 34px; }}
.ma-step {{ width: 24px; height: 24px; border-radius: 12px; background: #0F766E; color: #FFFFFF; font-size: 12px;
  font-weight: 600; display: inline-flex; align-items: center; justify-content: center; flex-shrink: 0; }}
.ma-section-title {{ font-size: 17px; font-weight: 600; color: #0F172A; }}
.ma-section-note {{ font-size: 12px; color: #5B6576; }}
.ma-card-num {{ width: 28px; height: 28px; border-radius: 8px; background: #E6F2F1; color: #0F5F58; font-weight: 600;
  font-size: 13px; display: inline-flex; align-items: center; justify-content: center; margin-bottom: 8px; }}
.ma-card-title {{ font-weight: 600; font-size: 16px; color: #0F172A; margin-bottom: 4px; }}
.ma-card-body {{ font-size: 14px; line-height: 1.5; color: #475467; min-height: 42px; }}

/* Buttons: flat teal primary, white secondary */
.stButton > button {{ border-radius: 10px; font-weight: 600; min-height: 42px; }}
.stButton > button[kind="secondary"] {{ background: #FFFFFF; border: 1px solid #D5DCE3; color: #0F172A; }}
.stButton > button[kind="secondary"]:hover {{ border-color: #0F766E; color: #0F766E; }}

/* Tabs, tables, alerts */
.stTabs [data-baseweb="tab-list"] {{ gap: 4px; border-bottom: 1px solid #E3E7ED; }}
.stTabs [data-baseweb="tab"] {{ min-height: 44px; font-weight: 500; }}
[data-testid="stDataFrame"], [data-testid="stTable"] {{ border: 1px solid #E3E7ED; border-radius: 12px; overflow: hidden; background: #FFFFFF; }}
[data-testid="stAlert"] {{ border-radius: 10px; }}
[data-testid="stExpander"] details {{ border-radius: 10px; border-color: #E3E7ED; background: #FFFFFF; }}
</style>
"""


def group_label_css(groups):
    """No longer needed: each group is a collapsible expander whose header is its label."""
    return ""


def inject_css(groups):
    st.markdown(_CSS.format(group_css=group_label_css(groups)), unsafe_allow_html=True)



def page_header(eyebrow, title, lead, chip=None, hero=False):
    """Eyebrow, title and one-line purpose, as on every board of the redesign."""
    chip_html = f'<span class="ma-chip">{chip}</span>' if chip else ""
    cls = "ma-title ma-hero" if hero else "ma-title"
    st.markdown(
        f'<div class="ma-header"><div><div class="ma-eyebrow">{eyebrow}</div>'
        f'<h1 class="{cls}">{title}</h1><p class="ma-lead">{lead}</p></div>{chip_html}</div>',
        unsafe_allow_html=True,
    )


def section_title(step, title, note=""):
    """Numbered section heading (the round teal step badge)."""
    note_html = f'<div class="ma-section-note-row">{note}</div>' if note else '<div style="height:8px"></div>'
    badge = f'<span class="ma-step">{step}</span>' if step else ""
    st.markdown(f'<div class="ma-section">{badge}<span class="ma-section-title">{title}</span></div>{note_html}',
                unsafe_allow_html=True)


def pill_html(text, tone="neutral"):
    fg, bg = TONES[tone]
    return f'<span class="ma-pill" style="color:{fg};background:{bg}">{text}</span>'


def tile_html(label, value, note="", tone=None):
    """A KPI tile drawn in HTML (for values that are not st.metric outputs)."""
    border = f"border-color:{TONE_BORDERS[tone]};" if tone else ""
    colour = f"color:{TONES[tone][0]};" if tone else ""
    return (f'<div class="ma-tile" style="{border}"><span class="ma-tile-label">{label}</span>'
            f'<span class="ma-tile-value" style="{colour}">{value}</span>'
            f'<span class="ma-tile-note">{note}</span></div>')


TONE_BORDERS = {"positive": "#CDE7D5", "caution": "#F3D9B5", "negative": "#F3C4C4", "info": "#C9D6F5",
                "neutral": "#E3E7ED"}

STATUS_TONES = {
    "Likely cost-effective": "positive", "Direct evidence": "positive", "Direct, post-hoc subgroup": "positive",
    "Borderline / other factors matter": "caution", "Indirect comparison needed": "info",
    "Indirect + post-hoc subgroup": "info", "Likely above threshold": "negative", "Evidence gap": "negative",
}


def style_status(df, column):
    """Colour a status column like the design's pills; values are unchanged."""
    def css(v):
        tone = STATUS_TONES.get(v)
        if not tone:
            return ""
        fg, bg = TONES[tone]
        return f"color: {fg}; background-color: {bg}; font-weight: 600"
    if column not in df.columns:
        return df
    return df.style.map(css, subset=[column])


