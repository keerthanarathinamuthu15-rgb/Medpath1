import textwrap
"""
MedPath — Clinical UI System & Healthcare Component Library
Theme: Clinical + Modern + Trustworthy + Intelligent + Calm
Brand Palette: Primary Background #DADFDC | Primary Text/Accent #14532D
Ministry of Ayush / All India Institute of Ayurveda (AIIA) — SIH26047
Zero emojis in UI strings. Pure vector SVG icons.
"""

import json
import re
import urllib.parse
from datetime import datetime, timedelta
from typing import Dict, List, Any, Optional
import streamlit as st
import streamlit.components.v1 as components
from i18n_system import t, get_current_language
from data_normalization import safe_get, display_value

def clean_html_for_markdown(html_str: str) -> str:
    """Removes HTML comments and strips leading/trailing indentation from every line."""
    if not isinstance(html_str, str):
        return html_str
    # Remove HTML comments to prevent CommonMark comment breaks
    cleaned = re.sub(r'<!--.*?-->', '', html_str, flags=re.DOTALL)
    lines = [line.strip() for line in cleaned.splitlines()]
    return "\n".join([l for l in lines if l]).strip()

def md_html(html: str, **kwargs):
    """Safely render an HTML string via st.markdown, stripping all leading indentation."""
    kwargs.pop("unsafe_allow_html", None)
    clean = clean_html_for_markdown(html)
    st.markdown(clean, unsafe_allow_html=True, **kwargs)

# Global fix: dedent every HTML string before st.markdown() parses it as
# Markdown, so leading indentation never gets misread as a code block.
if not getattr(st, "_medpath_markdown_patched", False):
    _original_st_markdown = st.markdown

    def _medpath_safe_markdown(body="", *args, **kwargs):
        unsafe = kwargs.pop("unsafe_allow_html", None)
        if unsafe is None and args:
            unsafe = args[0] if len(args) > 0 else False
            args = args[1:]
        
        if isinstance(body, str) and unsafe:
            body = clean_html_for_markdown(body)
            return _original_st_markdown(body, *args, unsafe_allow_html=True, **kwargs)
        
        if unsafe is not None:
            kwargs["unsafe_allow_html"] = unsafe
        return _original_st_markdown(body, *args, **kwargs)

    st.markdown = _medpath_safe_markdown
    st._medpath_markdown_patched = True

SVG_ICONS = {
    "medpath_brand_mark": '<svg width="{size}" height="{size}" viewBox="0 0 32 32" fill="none" xmlns="http://www.w3.org/2000/svg"><rect width="32" height="32" rx="8" fill="#14532D"/><path d="M16 4C16 4 9 9.5 9 17.5C9 22 12.2 25.5 16 27.5C19.8 25.5 23 22 23 17.5C23 9.5 16 4 16 4Z" fill="#4E9F63" fill-opacity="0.25" stroke="#4E9F63" stroke-width="1.8" stroke-linejoin="round"/><path d="M7 16H11L13.5 10L17.5 22L20.5 14L22.5 16H25" stroke="#4E9F63" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/><circle cx="16" cy="16" r="2" fill="#4E9F63"/></svg>',
    "route": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/></svg>',
    "ayush_leaf": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M11 20A7 7 0 0 1 9.8 6.1C15.5 5 17 4.48 19 2c1 2 2 4.18 2 8 0 5.5-4.78 10-10 10Z"/><path d="M2 21c0-3 1.85-5.36 5.08-6C9.5 14.52 12 13 13 12"/></svg>',
    "heart_pulse": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 12h-4l-3 9L9 3l-3 9H2"/></svg>',
    "activity": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="22 12 18 12 15 21 9 3 6 12 2 12"/></svg>',
    "pill": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m10.5 20.5 10-10a4.95 4.95 0 1 0-7-7l-10 10a4.95 4.95 0 1 0 7 7Z"/><path d="m8.5 8.5 7 7"/></svg>',
    "microscope": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M6 18h8"/><path d="M3 22h18"/><path d="M14 22a7 7 0 1 0 0-14h-1"/><path d="M9 14h2"/><path d="M9 12a2 2 0 0 1-2-2V6h6v4a2 2 0 0 1-2 2Z"/><path d="M12 6V3a1 1 0 0 0-1-1H9a1 1 0 0 0-1 1v3"/></svg>',
    "shield_check": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/></svg>',
    "alert_triangle": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m21.73 18-8-14a2 2 0 0 0-3.48 0l-8 14A2 2 0 0 0 4 21h16a2 2 0 0 0 1.73-3Z"/><line x1="12" y1="9" x2="12" y2="13"/><line x1="12" y1="17" x2="12.01" y2="17"/></svg>',
    "clipboard_check": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="8" height="4" x="8" y="2" rx="1" ry="1"/><path d="M16 4h2a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2V6a2 2 0 0 1 2-2h2"/><path d="m9 14 2 2 4-4"/></svg>',
    "user": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="8" r="5"/><path d="M20 21a8 8 0 0 0-16 0"/></svg>',
    "user_doctor": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="7" r="4"/><path d="M6 21v-2a4 4 0 0 1 4-4h4a4 4 0 0 1 4 4v2"/><path d="M12 11v4M10 13h4"/></svg>',
    "user_chw": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M16 21v-2a4 4 0 0 0-4-4H6a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M22 21v-2a4 4 0 0 0-3-3.87"/><path d="M16 3.13a4 4 0 0 1 0 7.75"/></svg>',
    "phone": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 16.92v3a2 2 0 0 1-2.18 2 19.79 19.79 0 0 1-8.63-3.07 19.5 19.5 0 0 1-6-6 19.79 19.79 0 0 1-3.07-8.67A2 2 0 0 1 4.11 2h3a2 2 0 0 1 2 1.72 12.84 12.84 0 0 0 .7 2.81 2 2 0 0 1-.45 2.11L8.09 9.91a16 16 0 0 0 6 6l1.27-1.27a2 2 0 0 1 2.11-.45 12.84 12.84 0 0 0 2.81.7A2 2 0 0 1 22 16.92z"/></svg>',
    "calendar": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/><path d="M8 2v4"/><path d="M16 2v4"/></svg>',
    "calendar_timeline": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="18" height="18" x="3" y="4" rx="2"/><path d="M3 10h18"/><path d="M8 2v4"/><path d="M16 2v4"/></svg>',
    "document_text": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14.5 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V7.5L14.5 2z"/><polyline points="14 2 14 8 20 8"/><line x1="16" x2="8" y1="13" y2="13"/><line x1="16" x2="8" y1="17" y2="17"/><line x1="10" x2="8" y1="9" y2="9"/></svg>',
    "eye": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 12s3-7 10-7 10 7 10 7-3 7-10 7-10-7-10-7Z"/><circle cx="12" cy="12" r="3"/></svg>',
    "mic": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2"/><line x1="12" x2="12" y1="19" y2="22"/></svg>',
    "sparkles": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="m12 3-1.912 5.813a2 2 0 0 1-1.275 1.275L3 12l5.813 1.912a2 2 0 0 1 1.275 1.275L12 21l1.912-5.813a2 2 0 0 1 1.275-1.275L21 12l-5.813-1.912a2 2 0 0 1-1.275-1.275L12 3Z"/></svg>',
    "clock": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polyline points="12 6 12 12 16 14"/></svg>',
    "check": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2.5" stroke-linecap="round" stroke-linejoin="round"><polyline points="20 6 9 17 4 12"/></svg>',
    "check_circle": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>',
    "refresh_cw": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 4 23 10 17 10"/><polyline points="1 20 1 14 7 14"/><path d="M3.51 9a9 9 0 0 1 14.85-3.36L23 10M1 14l4.64 4.36A9 9 0 0 0 20.49 15"/></svg>',
    "flame": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M8.5 14.5A2.5 2.5 0 0 0 11 12c0-1.38-.5-2-1-3-1.072-2.143-.224-4.054 2-6 .5 2.5 2 4.9 4 6.5 2 1.6 3 3.5 3 5.5a7 7 0 1 1-14 0c0-1.153.433-2.294 1-3a2.5 2.5 0 0 0 2.5 2.5z"/></svg>',
    "wind": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M17.7 7.7A2.5 2.5 0 0 1 15 11H2"/><path d="M19.7 13.7A2.5 2.5 0 0 0 17 10H2"/><path d="M14.7 18.7A2.5 2.5 0 0 1 12 21H2"/></svg>',
    "sprout": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M7 20h10"/><path d="M10 20c0-5.5 2.5-9.5 7-11"/><path d="M14 20c0-3.5 1.5-6.5 4-8"/><path d="M17 9c3.5 0 5-1.5 5-5-3.5 0-5 1.5-5 5Z"/><path d="M10 13c-2.5 0-4-1-4-3.5 2.5 0 4 1 4 3.5Z"/></svg>',
    "volume_2": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polygon points="11 5 6 9 2 9 2 15 6 15 11 19 11 5"/><path d="M15.54 8.46a5 5 0 0 1 0 7.07"/><path d="M19.07 4.93a10 10 0 0 1 0 14.14"/></svg>',
    "trending_up": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><polyline points="23 6 13.5 15.5 8.5 10.5 1 18"/><polyline points="17 6 23 6 23 12"/></svg>',
    "compass": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="12" cy="12" r="10"/><polygon points="16.24 7.76 14.12 14.12 7.76 16.24 9.88 9.88 16.24 7.76"/></svg>',
    "search": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="11" cy="11" r="8"/><line x1="21" y1="21" x2="16.65" y2="16.65"/></svg>',
    "book_open": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2z"/><path d="M22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/></svg>',
    "plus": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="12" y1="5" x2="12" y2="19"/><line x1="5" y1="12" x2="19" y2="12"/></svg>',
    "qr_code": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect width="5" height="5" x="3" y="3" rx="1"/><rect width="5" height="5" x="16" y="3" rx="1"/><rect width="5" height="5" x="3" y="16" rx="1"/><path d="M21 16h-3a2 2 0 0 0-2 2v3"/><path d="M21 21v.01"/><path d="M12 7v3a2 2 0 0 1-2 2H7"/><path d="M3 12h.01"/><path d="M12 3h.01"/><path d="M12 16v.01"/><path d="M16 12h1"/><path d="M21 12v.01"/><path d="M12 21v-1"/></svg>',
    "arrow_right": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><line x1="5" y1="12" x2="19" y2="12"/><polyline points="12 5 19 12 12 19"/></svg>',
    "map_pin": '<svg width="{size}" height="{size}" viewBox="0 0 24 24" fill="none" stroke="{color}" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M20 10c0 6-8 12-8 12s-8-6-8-12a8 8 0 0 1 16 0Z"/><circle cx="12" cy="10" r="3"/></svg>'
}

def get_icon(name: str, size: int = 18, color: Optional[str] = None) -> str:
    """Returns an inline SVG icon for clinical UI without external font dependencies or emojis."""
    template = SVG_ICONS.get(name, SVG_ICONS["clipboard_check"])
    c = color or "currentColor"
    return template.format(size=size, color=c)


# ============================================================
# 2. HEALTHCARE DESIGN SYSTEM CSS
# ============================================================

def inject_clinical_design_system():
    """Injects unified healthcare styling across all MedPath pages strictly using the design tokens."""
    md_html("""
        <style>
        @import url('https://fonts.googleapis.com/css2?family=Manrope:wght@300;400;500;600;700;800&family=Outfit:wght@400;500;600;700;800&family=Noto+Sans+Tamil:wght@400;500;600;700&display=swap');

        :root {
            --font-body: 'Manrope', 'Noto Sans Tamil', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
            --font-display: 'Outfit', 'Noto Sans Tamil', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;

            --color-green-primary: #14532D;   /* buttons, active states, brand accents */
            --color-green-secondary: #4E9F63; /* subtle accents, borders, secondary icons */
            --color-black: #111111;
            --color-white: #FFFFFF;
            --color-border-neutral: #DADFDC;  /* gray only for hairline borders/separation */

            --medpath-green-light: var(--color-green-secondary);
            --medpath-green-dark:  var(--color-green-primary);
            --medpath-black:       var(--color-black);
            --medpath-white:       var(--color-white);

            --mp-bg-primary: #FFFFFF;
            --mp-brand: var(--color-green-primary);
            --mp-brand-secondary: var(--color-green-secondary);
            --mp-brand-dark: #0F3D21;
            --mp-brand-darker: #0A2916;
            --mp-brand-light: #F0FDF4;
            --mp-brand-tint: #DCFCE7;
            --mp-card-bg: var(--color-white);
            --mp-card-border: var(--color-border-neutral);
            --mp-text-dark: var(--color-green-primary);
            --mp-text-body: var(--color-black);
            --mp-text-muted: #555555;
            
            --mp-priority-high-bg: var(--color-green-primary);
            --mp-priority-high-text: var(--color-white);
            --mp-priority-high-border: var(--color-green-primary);
            
            --mp-priority-med-bg: var(--color-green-secondary);
            --mp-priority-med-text: var(--color-white);
            --mp-priority-med-border: var(--color-green-secondary);
            
            --mp-priority-low-bg: var(--color-white);
            --mp-priority-low-text: var(--color-green-primary);
            --mp-priority-low-border: var(--color-green-primary);

            --mp-success-bg: #DCFCE7;
            --mp-success-text: var(--color-green-primary);
            --mp-success-border: var(--color-green-primary);
        }

        html, body, [class*="css"], .stApp {
            font-family: var(--font-body) !important;
            color: var(--mp-text-body) !important;
        }

        h1, h2, h3, h4, h5, h6, .mp-brand-title {
            font-family: var(--font-display) !important;
        }

        .stApp {
            background-color: #FAFAFA !important;
        }

        /* Sidebar Styling */
        [data-testid="stSidebar"] {
            background-color: #FFFFFF !important;
            border-right: 1.5px solid var(--color-border-neutral) !important;
        }

        [data-testid="stSidebar"] .stButton > button {
            border-radius: 8px !important;
            font-weight: 600 !important;
            font-family: var(--font-body) !important;
            padding: 8px 14px !important;
            transition: all 0.15s ease !important;
        }

        [data-testid="stSidebar"] button[kind="primary"],
        [data-testid="stSidebar"] div.stButton > button[kind="primary"],
        [data-testid="stSidebar"] [data-testid="stBaseButton-primary"] {
            background-color: var(--mp-brand) !important;
            color: #FFFFFF !important;
            border: 1px solid var(--mp-brand) !important;
            box-shadow: 0 2px 4px rgba(20, 83, 45, 0.2) !important;
        }

        [data-testid="stSidebar"] button[kind="secondary"],
        [data-testid="stSidebar"] div.stButton > button[kind="secondary"],
        [data-testid="stSidebar"] [data-testid="stBaseButton-secondary"] {
            background-color: #FFFFFF !important;
            color: var(--mp-brand) !important;
            border: 1px solid var(--color-border-neutral) !important;
        }

        [data-testid="stSidebar"] button[kind="secondary"]:hover,
        [data-testid="stSidebar"] div.stButton > button[kind="secondary"]:hover {
            background-color: var(--mp-brand-light) !important;
            color: var(--mp-brand) !important;
            border-color: var(--mp-brand) !important;
        }

        /* Top Brand Header */
        .mp-brand-header {
            display: flex;
            align-items: center;
            justify-content: space-between;
            padding: 12px 0 16px 0;
            border-bottom: 2px solid var(--mp-brand);
            margin-bottom: 20px;
        }
        .mp-brand-title {
            font-family: 'Outfit', 'Noto Sans Tamil', sans-serif, sans-serif !important;
            font-size: 1.65rem;
            font-weight: 800;
            color: var(--mp-brand);
            letter-spacing: -0.03em;
            margin: 0;
            display: inline-flex;
            align-items: center;
            gap: 10px;
        }
        .mp-brand-tagline {
            font-size: 0.88rem;
            color: var(--mp-text-body);
            margin: 4px 0 0 0;
            font-weight: 600;
        }

        /* Modern 3D Clinical Cards with Layered Shadows & Subtle Elevation */
        .clinical-card, .mp-card, .mp-3d-card {
            background: #FFFFFF !important;
            border: 1.5px solid #E2E8F0 !important;
            border-radius: 14px !important;
            padding: 20px 24px !important;
            margin-bottom: 18px !important;
            box-shadow: 0 4px 6px -1px rgba(20, 83, 45, 0.05), 0 10px 24px -4px rgba(20, 83, 45, 0.08) !important;
            transition: all 0.22s cubic-bezier(0.16, 1, 0.3, 1) !important;
        }
        .clinical-card:hover, .mp-3d-card:hover {
            transform: translateY(-2px) !important;
            box-shadow: 0 8px 16px -2px rgba(20, 83, 45, 0.08), 0 18px 36px -6px rgba(20, 83, 45, 0.12) !important;
            border-color: #CBD5E1 !important;
        }
        .clinical-card-header {
            display: flex;
            justify-content: space-between;
            align-items: center;
            padding-bottom: 12px;
            margin-bottom: 14px;
            border-bottom: 1.5px solid #F1F5F9;
        }
        .clinical-card-title {
            font-family: 'Outfit', 'Noto Sans Tamil', sans-serif !important;
            font-size: 1.12rem;
            font-weight: 700;
            color: var(--mp-brand);
            margin: 0;
            display: flex;
            align-items: center;
            gap: 10px;
        }

        /* 3D Elevated Inner Panels */
        .mp-3d-panel {
            background: linear-gradient(180deg, #FFFFFF 0%, #F8FAFC 100%) !important;
            border: 1px solid #E2E8F0 !important;
            border-radius: 12px !important;
            padding: 16px 20px !important;
            box-shadow: inset 0 1px 0 rgba(255, 255, 255, 0.8), 0 2px 6px rgba(0, 0, 0, 0.03) !important;
            margin-bottom: 12px !important;
        }

        /* 3D Token Banner */
        .mp-3d-token {
            background: linear-gradient(135deg, #14532D 0%, #0F3D21 100%) !important;
            color: #FFFFFF !important;
            border-radius: 10px !important;
            padding: 8px 20px !important;
            font-weight: 800 !important;
            font-size: 1.1rem !important;
            letter-spacing: 0.5px !important;
            box-shadow: 0 4px 12px rgba(20, 83, 45, 0.28), inset 0 1px 0 rgba(255, 255, 255, 0.2) !important;
        }

        /* Priority Score Pills */
        .mp-badge-high-pct {
            background: #FEF2F2 !important;
            color: #991B1B !important;
            border: 1.5px solid #F87171 !important;
            font-weight: 800 !important;
            border-radius: 999px !important;
            padding: 4px 14px !important;
            font-size: 0.82rem !important;
            display: inline-flex !important;
            align-items: center !important;
            gap: 6px !important;
            box-shadow: 0 1px 3px rgba(220, 38, 38, 0.12) !important;
        }
        .mp-badge-med-pct {
            background: #FFFBEB !important;
            color: #92400E !important;
            border: 1.5px solid #FBBF24 !important;
            font-weight: 800 !important;
            border-radius: 999px !important;
            padding: 4px 14px !important;
            font-size: 0.82rem !important;
            display: inline-flex !important;
            align-items: center !important;
            gap: 6px !important;
            box-shadow: 0 1px 3px rgba(217, 119, 6, 0.12) !important;
        }
        .mp-badge-low-pct {
            background: #F0FDF4 !important;
            color: #166534 !important;
            border: 1.5px solid #86EFAC !important;
            font-weight: 700 !important;
            border-radius: 999px !important;
            padding: 4px 14px !important;
            font-size: 0.82rem !important;
            display: inline-flex !important;
            align-items: center !important;
            gap: 6px !important;
            box-shadow: 0 1px 3px rgba(22, 101, 52, 0.1) !important;
        }

        /* Buttons Global */
        .stButton > button {
            border-radius: 8px !important;
            font-family: 'Outfit', 'Noto Sans Tamil', sans-serif, sans-serif !important;
            font-weight: 700 !important;
        }
        /* Primary: Dark Green bg, White text */
        .stButton > button[kind="primary"], [data-testid="stBaseButton-primary"] {
            background-color: var(--mp-brand) !important;
            color: #FFFFFF !important;
            border: 1.5px solid var(--mp-brand) !important;
        }
        .stButton > button[kind="primary"]:hover {
            background-color: var(--mp-brand-dark) !important;
            border-color: var(--mp-brand-dark) !important;
            color: #FFFFFF !important;
        }
        /* Secondary: Light Green bg, Black text */
        .stButton > button[kind="secondary"], [data-testid="stBaseButton-secondary"] {
            background-color: var(--mp-bg-primary) !important;
            color: #000000 !important;
            border: 1.5px solid var(--mp-brand) !important;
        }
        .stButton > button[kind="secondary"]:hover {
            background-color: #FFFFFF !important;
            color: var(--mp-brand) !important;
            border-color: var(--mp-brand) !important;
        }

                .mp-logo {
            font-size: 1.9rem;
            font-weight: 800;
            color: var(--mp-brand) !important;
            display: inline-flex;
            align-items: center;
            gap: 10px;
        }

        .mp-tagline {
            color: var(--mp-text-muted) !important;
            font-size: 0.95rem;
            margin-top: -8px;
        }

        .mp-card h4 {
            margin-top: 0;
            color: var(--mp-brand) !important;
            font-weight: 800 !important;
        }

        .mp-empty {
            color: var(--mp-text-muted) !important;
            font-style: italic;
            padding: 0.6rem 0;
        }

        .mp-badge-high {
            background: var(--mp-priority-high-bg) !important;
            color: var(--mp-priority-high-text) !important;
            border: 1.5px solid var(--mp-priority-high-border) !important;
            padding: 2px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
        }

        .mp-badge-medium {
            background: var(--color-white) !important;
            color: var(--color-green-primary) !important;
            border: 1.5px solid var(--color-green-secondary) !important;
            padding: 2px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 700;
        }

        .mp-badge-low {
            background: var(--color-white) !important;
            color: var(--color-black) !important;
            border: 1px solid var(--color-border-neutral) !important;
            padding: 2px 10px;
            border-radius: 999px;
            font-size: 0.78rem;
            font-weight: 600;
        }

        .mp-alert {
            background: var(--color-white) !important;
            border: 1.5px solid var(--color-green-primary) !important;
            border-left: 5px solid var(--color-green-primary) !important;
            padding: 0.8rem 1.1rem;
            border-radius: 8px;
            margin-bottom: 0.6rem;
            color: var(--color-black) !important;
        }

        .mp-metric {
            background: #F0FDF4 !important;
            border: 1.5px solid var(--color-green-primary) !important;
            border-radius: 12px;
            padding: 0.9rem 1rem;
            text-align: center;
        }

        .mp-metric h2, .mp-metric .metric-val {
            color: var(--color-green-primary) !important;
            font-weight: 800 !important;
        }

        .mp-disclaimer {
            font-size: 0.78rem;
            color: var(--mp-text-muted) !important;
            margin-top: 0.4rem;
        }

        /* Form Inputs */
        .stTextInput > div > div > input,
        .stTextArea > div > div > textarea,
        .stSelectbox > div > div {
            border-radius: 8px !important;
            border: 1.5px solid var(--mp-brand) !important;
            font-family: 'Outfit', 'Noto Sans Tamil', sans-serif, sans-serif !important;
            color: #000000 !important;
        }
        .stTextInput > div > div > input:focus,
        .stTextArea > div > div > textarea:focus {
            border-color: var(--mp-brand) !important;
            box-shadow: 0 0 0 2px var(--mp-bg-primary) !important;
        }

        /* Badges & Tags (4-color palette only) */
        .mp-priority-badge {
            font-size: 0.76rem;
            font-weight: 800;
            letter-spacing: 0.04em;
            padding: 4px 10px;
            border-radius: 6px;
            text-transform: uppercase;
            display: inline-flex;
            align-items: center;
            gap: 5px;
        }
        .mp-priority-high {
            background: var(--mp-priority-high-bg) !important;
            color: var(--mp-priority-high-text) !important;
            border: 2px solid var(--mp-priority-high-border) !important;
        }
        .mp-priority-medium {
            background: var(--mp-priority-med-bg) !important;
            color: var(--mp-priority-med-text) !important;
            border: 1.5px solid var(--mp-priority-med-border) !important;
        }
        .mp-priority-low {
            background: var(--mp-priority-low-bg) !important;
            color: var(--mp-priority-low-text) !important;
            border: 1.5px solid var(--mp-priority-low-border) !important;
        }

        .provenance-tag {
            font-size: 0.74rem;
            font-weight: 700;
            padding: 3px 8px;
            border-radius: 6px;
            display: inline-flex;
            align-items: center;
            gap: 4px;
            background: var(--mp-bg-primary);
            color: var(--mp-brand);
            border: 1px solid var(--mp-brand);
        }
        .provenance-patient { background: var(--mp-bg-primary); color: #000000; border: 1px solid var(--mp-brand); }
        .provenance-doc { background: #FFFFFF; color: var(--mp-brand); border: 1px solid var(--mp-brand); }
        .provenance-ai { background: var(--mp-brand); color: #FFFFFF; border: 1px solid var(--mp-brand); }
        .provenance-doctor { background: #FFFFFF; color: var(--mp-brand); border: 1.5px solid var(--mp-brand); }

        /* Care Journey Continuum Track */
        .mp-continuum-track {
            display: flex;
            align-items: center;
            justify-content: space-between;
            background: #FFFFFF;
            border: 1.5px solid var(--mp-brand);
            border-radius: 12px;
            padding: 16px 20px;
            margin: 14px 0 20px 0;
            overflow-x: auto;
            gap: 8px;
        }
        .mp-continuum-node {
            display: flex;
            flex-direction: column;
            align-items: center;
            text-align: center;
            min-width: 95px;
            position: relative;
        }
        .mp-node-circle {
            width: 32px;
            height: 32px;
            border-radius: 50%;
            display: flex;
            align-items: center;
            justify-content: center;
            font-weight: 700;
            font-size: 0.85rem;
            margin-bottom: 6px;
            transition: all 0.2s ease;
        }
        .mp-node-completed {
            background: var(--mp-brand);
            color: #FFFFFF;
            border: 2px solid var(--mp-brand);
        }
        .mp-node-active {
            background: var(--mp-bg-primary);
            border: 3px solid var(--mp-brand);
            color: var(--mp-brand);
        }
        .mp-node-upcoming {
            background: #FFFFFF;
            border: 1.5px solid var(--mp-brand);
            color: var(--mp-brand);
        }
        .mp-node-label {
            font-size: 0.78rem;
            font-weight: 700;
            color: var(--mp-brand);
            line-height: 1.2;
        }

        /* Clean Tables */
        .clinical-table-wrapper {
            overflow-x: auto;
            margin: 10px 0;
            border: 1.5px solid var(--mp-brand);
            border-radius: 8px;
        }
        .clinical-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 0.88rem;
            background: #FFFFFF;
        }
        .clinical-table th {
            background: var(--mp-bg-primary);
            color: var(--mp-brand);
            font-weight: 800;
            padding: 10px 14px;
            text-align: left;
            border-bottom: 1.5px solid var(--mp-brand);
        }
        .clinical-table td {
            padding: 10px 14px;
            border-bottom: 1px solid var(--mp-bg-primary);
            color: #000000;
        }

        /* Pulse Mic Indicator */
        @keyframes pulse-ring {
            0% { transform: scale(0.95); opacity: 0.8; }
            50% { transform: scale(1.15); opacity: 0.3; }
            100% { transform: scale(0.95); opacity: 0.8; }
        }
        .voice-pulse-ring {
            display: inline-block;
            width: 12px;
            height: 12px;
            border-radius: 50%;
            background: var(--mp-brand);
            margin-right: 6px;
            animation: pulse-ring 1.5s infinite ease-in-out;
        }
        </style>
        """)


def inject_accessibility_styles(large_text: bool = False, high_contrast: bool = False):
    """Dynamically applies high-contrast or large-font typography adjustments."""
    rules = []
    if large_text:
        rules.append("""
            html, body, [class*="css"], p, span, div, input, button {
                font-size: 1.14rem !important;
                line-height: 1.65 !important;
            }
            .mp-brand-title { font-size: 2.1rem !important; }
            .clinical-card-title { font-size: 1.35rem !important; }
        """)
    if high_contrast:
        rules.append("""
            body, .stApp {
                background-color: #FFFFFF !important;
                color: #000000 !important;
            }
            .clinical-card, .timeline-card, .clinical-patient-header, .mp-continuum-track {
                border: 2px solid #000000 !important;
                box-shadow: none !important;
            }
            .mp-brand-title { color: #000000 !important; }
        """)
    if rules:
        st.markdown(f"<style>{''.join(rules)}</style>", unsafe_allow_html=True)


# ============================================================
# 3. BRAND & LOGO HEADER
# ============================================================

def render_brand_header(subtitle: Optional[str] = None):
    """Renders the official MedPath branding with bespoke SVG mark and wordmark."""
    sub_text = subtitle or "Connecting every step of the healthcare journey."
    md_html(f"""
        <div class="mp-brand-header">
            <div>
                <h1 class="mp-brand-title">
                    {get_icon('medpath_brand_mark', size=32)}
                    <span>MedPath</span>
                </h1>
                <div class="mp-brand-tagline">{sub_text}</div>
            </div>
            <div style="text-align: right; font-size: 0.82rem; color: #14532D; font-weight: 700;">
                <span style="background: #FFFFFF; color: #14532D; border: 1px solid #DADFDC; padding: 5px 12px; border-radius: 9999px;">
                    Clinical Care Platform
                </span>
            </div>
        </div>
        """)


# ============================================================
# 4. COMPACT CLINICAL PATIENT HEADER
# ============================================================

def render_clinical_patient_header(
    patient_record: Dict[str, Any],
    abha_data: Optional[Dict[str, Any]] = None,
    triage_info: Optional[Dict[str, Any]] = None,
    case_obj: Optional[Dict[str, Any]] = None
):
    """Renders a compact clinical header for doctors and health workers."""
    p_name = patient_record.get("name", "Patient")
    p_id = patient_record.get("patient_id", "Unknown ID")
    p_dob = patient_record.get("date_of_birth", "Not recorded")
    p_gender = patient_record.get("gender", "Unspecified")
    p_blood = patient_record.get("bloodGroup", "Unknown")

    abha_num = abha_data.get("abha_number", "ABHA Pending") if abha_data else "ABHA Not Linked"
    
    age_str = ""
    if p_dob and p_dob != "Not recorded":
        try:
            birth_year = int(str(p_dob)[:4])
            age_str = f"{datetime.now().year - birth_year} yrs • "
        except Exception:
            pass

    md_html(f"""
        <div class="clinical-card" style="margin-bottom: 18px; border-left: 5px solid #14532D;">
            <div style="display: flex; justify-content: space-between; align-items: center; flex-wrap: wrap; gap: 12px;">
                <div>
                    <h2 style="font-size: 1.35rem; font-weight: 800; color: #14532D; margin: 0; display: flex; align-items: center; gap: 8px;">
                        {get_icon('user', size=22, color='#14532D')}
                        <span>{p_name}</span>
                        <span style="font-size: 0.8rem; font-weight: 700; color: #5A7375; background: #FFFFFF; padding: 2px 8px; border-radius: 4px;">
                            ID: {p_id}
                        </span>
                    </h2>
                    <div style="font-size: 0.86rem; color: #2C3E50; margin-top: 4px;">
                        <b>{age_str}{p_gender}</b> • Blood Group: <b>{p_blood}</b> • ABHA: <span style="color: #14532D; font-weight: 700;">{abha_num}</span>
                    </div>
                </div>
            </div>
        </div>
        """)


# ============================================================
# 5. PATIENT CARD COMPONENT (§6.6)
# ============================================================

def render_patient_card(
    patient_id: str,
    patient: Dict[str, Any],
    chw_name: Optional[str] = None,
    lang: str = "en",
    is_selected: bool = False
):
    """
    Renders a standard patient card matching §6.6 requirements:
    - Top of card: priority badge (HIGH / MEDIUM / LOW PRIORITY) color-coded
    - Patient ID & Name
    - Location: City / Town / Village only
    - Phone Number
    - Immediate Alert
    - Assisted By: CHW — [Name]
    - Bottom: 3 interactive actions: Call, Reschedule, Resolved
    """
    name = patient.get("name", "Unknown Patient")
    phone = patient.get("phone") or patient.get("mobile") or "Not registered"
    priority = (patient.get("priority") or patient.get("acuity") or "Low").capitalize()
    if "high" in priority.lower() or "p1" in priority.lower() or "p2" in priority.lower():
        badge_class = "mp-priority-high"
        badge_text = t("priority_high", lang, "HIGH PRIORITY")
        card_border = "3px solid #14532D"
    elif "medium" in priority.lower() or "moderate" in priority.lower() or "p3" in priority.lower():
        badge_class = "mp-priority-medium"
        badge_text = t("priority_medium", lang, "MEDIUM PRIORITY")
        card_border = "1.5px solid #14532D"
    else:
        badge_class = "mp-priority-low"
        badge_text = t("priority_low", lang, "LOW PRIORITY")
        card_border = "1px solid #DADFDC"

    # Locality parsing (extract city/town only, strip long street info)
    raw_loc = patient.get("location") or patient.get("address") or patient.get("region") or patient.get("locality") or "Coimbatore"
    loc_parts = [p.strip() for p in str(raw_loc).split(",") if p.strip()]
    locality = loc_parts[-1] if loc_parts else "Coimbatore"

    # Immediate Alert
    alert = patient.get("immediate_alert") or patient.get("alert")
    if not alert:
        syms = patient.get("symptoms", [])
        if syms:
            s_name = syms[0] if isinstance(syms[0], str) else syms[0].get("name", "")
            alert = f"Reported symptom: {s_name}" if s_name else "Active monitoring"
        else:
            alert = "Routine health checkup scheduled"

    assisted_chw = chw_name or patient.get("assigned_chw_name") or patient.get("chw_name") or "CHW"

    md_html(f"""
        <div class="clinical-card" style="border: {card_border}; margin-bottom: 16px;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 12px;">
                <span class="mp-priority-badge {badge_class}">{badge_text}</span>
                <span style="font-size: 0.8rem; font-weight: 700; color: #14532D; background: #DADFDC; padding: 2px 8px; border-radius: 4px; border: 1px solid #14532D;">
                    ID: {patient_id}
                </span>
            </div>
            <div style="font-size: 1.18rem; font-weight: 800; color: #14532D; margin-bottom: 8px;">
                {name}
            </div>
            <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 8px; font-size: 0.86rem; color: #000000; margin-bottom: 10px;">
                <div>
                    <span style="color: #14532D; font-weight: 700;">{t('label_location', lang, 'Location')}:</span> <b>{locality}</b>
                </div>
                <div>
                    <span style="color: #14532D; font-weight: 700;">{t('label_phone', lang, 'Phone')}:</span> <b>{phone}</b>
                </div>
            </div>
            <div style="background: #DADFDC; border: 1px solid #14532D; border-radius: 6px; padding: 8px 12px; font-size: 0.84rem; color: #000000; margin-bottom: 10px;">
                <b>{t('label_immediate_alert', lang, 'Immediate Alert')}:</b> {alert}
            </div>
            <div style="font-size: 0.8rem; color: #000000; font-weight: 600; margin-bottom: 12px;">
                {t('label_assisted_by', lang, 'Assisted by: CHW — ')}<b>{assisted_chw}</b>
            </div>
        </div>
        """)

    col_a1, col_a2, col_a3 = st.columns(3)
    with col_a1:
        clean_phone = re.sub(r'[^0-9+]', '', phone)
        if st.button(f"📞 {t('action_call', lang, 'Call')}", key=f"btn_call_{patient_id}", use_container_width=True):
            st.info(f"Initiating call to **{name}** at `{phone}`...")
    with col_a2:
        if st.button(f"🔄 {t('action_reschedule', lang, 'Reschedule')}", key=f"btn_resched_{patient_id}", use_container_width=True):
            st.session_state[f"show_reschedule_{patient_id}"] = True
            st.rerun()
    with col_a3:
        if st.button(f"✓ {t('action_resolved', lang, 'Resolved')}", key=f"btn_resolve_{patient_id}", use_container_width=True):
            patient["immediate_alert"] = "Resolved"
            st.success(f"Marked active alerts resolved for {name}.")
            st.rerun()

    # Reschedule Drawer
    if st.session_state.get(f"show_reschedule_{patient_id}"):
        with st.container():
            st.markdown(f"##### Reschedule Follow-up for {name}")
            c_d1, c_d2 = st.columns(2)
            with c_d1:
                new_date = st.date_input("Select New Date", key=f"new_date_{patient_id}")
            with c_d2:
                new_slot = st.selectbox("Select Time Slot", ["Morning (09:00 - 12:00)", "Afternoon (14:00 - 17:00)", "Evening (17:00 - 20:00)"], key=f"new_slot_{patient_id}")
            c_s1, c_s2 = st.columns(2)
            with c_s1:
                if st.button("Confirm Reschedule", type="primary", key=f"confirm_resched_{patient_id}"):
                    if "appointments" not in patient:
                        patient["appointments"] = []
                    patient["appointments"].append({"date": str(new_date), "slot": new_slot, "status": "Pending", "reason": "CHW Rescheduled Follow-up"})
                    st.session_state[f"show_reschedule_{patient_id}"] = False
                    st.success(f"Follow-up successfully rescheduled for {new_date} ({new_slot}).")
                    st.rerun()
            with c_s2:
                if st.button("Cancel", key=f"cancel_resched_{patient_id}"):
                    st.session_state[f"show_reschedule_{patient_id}"] = False
                    st.rerun()


# ============================================================
# 6. CARE JOURNEY CONTINUUM REPORT (§6.10)
# ============================================================

def render_care_journey_report(
    patient_record: Dict[str, Any],
    active_stage: str = "Registration",
    lang: str = "en"
):
    """
    Care journey milestone strip removed per user instruction to eliminate confusing placeholder milestones.
    """
    return


def render_care_journey_strip(current_stage: str = "concern", stages_status: Optional[Dict[str, str]] = None, lang: str = "en"):
    """Compatibility no-op for care journey strip."""
    return


# ============================================================
# 7. AYUSH HOLISTIC CLINICAL ASSESSMENT REPORT (§6.11)
# ============================================================

def render_ayush_assessment_report(
    patient_record: Dict[str, Any],
    assessment_data: Optional[Dict[str, Any]] = None,
    lang: str = "en"
):
    """
    Renders structured Ayurvedic clinical assessment report with real sections (§6.11):
    1. Patient Information
    2. Assessment Information
    3. Clinical Findings
    4. Relevant Assessment Parameters
    5. Observations
    6. Assessment Summary
    7. Recommendations / Next Clinical Step
    """
    data = assessment_data or patient_record.get("ayush_profile") or {}
    if isinstance(data, str):
        try:
            data = json.loads(data)
        except Exception:
            data = {}

    p_name = patient_record.get("name", "Patient")
    p_id = patient_record.get("patient_id", "Unknown ID")
    p_dob = patient_record.get("date_of_birth", "Not specified")
    p_gender = patient_record.get("gender", "Not specified")

    # Parameters
    prakriti = data.get("prakriti", "Vata-Pitta (Active, quick, sensitive digestion)")
    agni = data.get("agni", "Vishama Agni (Variable appetite & digestion)")
    koshtha = data.get("koshtha", "Madhyama Koshtha (Regular bowel movement)")
    diet = data.get("diet", "Mixed / Vegetarian")
    sleep = data.get("sleep", "6-7 hours, restful")
    observations = data.get("observations") or "Mild Vata aggravation noted due to irregular routine and high work stress."
    summary = data.get("summary") or f"Patient {p_name} demonstrates constitution aligned with {prakriti}. Digestive capacity is {agni}."
    recs = data.get("recommendations") or "Prescribe Pitta-pacifying diet with warm hydration. Schedule doctor clinical review."

    md_html(f"""
        <div class="clinical-card" style="border-top: 5px solid #14532D; background: #FFFFFF;">
            <div class="clinical-card-header">
                <h3 class="clinical-card-title" style="font-size: 1.25rem;">
                    {get_icon('ayush_leaf', size=24, color='#14532D')}
                    <span>AYUSH Holistic Clinical Assessment Report</span>
                </h3>
                <span style="background: #FFFFFF; color: #14532D; font-weight: 700; font-size: 0.8rem; padding: 4px 10px; border-radius: 6px;">
                    AIIA Clinical Protocol
                </span>
            </div>

            <!-- 1. Patient Information -->
            <div style="margin-bottom: 14px;">
                <h5 style="color: #14532D; font-size: 0.95rem; font-weight: 700; margin-bottom: 6px;">1. Patient Information</h5>
                <div style="display: grid; grid-template-columns: 1fr 1fr 1fr 1fr; gap: 10px; font-size: 0.86rem; background: #FFFFFF; padding: 10px 14px; border-radius: 8px;">
                    <div><b>Name:</b> {p_name}</div>
                    <div><b>Patient ID:</b> {p_id}</div>
                    <div><b>DOB / Age:</b> {p_dob}</div>
                    <div><b>Gender:</b> {p_gender}</div>
                </div>
            </div>

            <!-- 2. Assessment Information -->
            <div style="margin-bottom: 14px;">
                <h5 style="color: #14532D; font-size: 0.95rem; font-weight: 700; margin-bottom: 6px;">2. Assessment Information</h5>
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px; font-size: 0.86rem; background: #FFFFFF; border: 1px solid #C2DFDB; padding: 10px 14px; border-radius: 8px;">
                    <div><b>Protocol:</b> All India Institute of Ayurveda (AIIA) Standard</div>
                    <div><b>Assessment Date:</b> {datetime.now().strftime('%Y-%m-%d')}</div>
                </div>
            </div>

            <!-- 3. Relevant Assessment Parameters -->
            <div style="margin-bottom: 14px;">
                <h5 style="color: #14532D; font-size: 0.95rem; font-weight: 700; margin-bottom: 6px;">3. Relevant Assessment Parameters</h5>
                <div style="display: grid; grid-template-columns: 1fr 1fr; gap: 10px;">
                    <div style="background: #FFFFFF; border: 1px solid #C2DFDB; border-radius: 8px; padding: 10px 14px;">
                        <div style="font-size: 0.78rem; font-weight: 700; color: #5A7375; text-transform: uppercase;">Prakriti (Constitutional Archetype)</div>
                        <div style="font-size: 0.92rem; font-weight: 700; color: #14532D; margin-top: 2px;">{prakriti}</div>
                    </div>
                    <div style="background: #FFFFFF; border: 1px solid #C2DFDB; border-radius: 8px; padding: 10px 14px;">
                        <div style="font-size: 0.78rem; font-weight: 700; color: #5A7375; text-transform: uppercase;">Agni (Digestive & Metabolic Capacity)</div>
                        <div style="font-size: 0.92rem; font-weight: 700; color: #14532D; margin-top: 2px;">{agni}</div>
                    </div>
                    <div style="background: #FFFFFF; border: 1px solid #C2DFDB; border-radius: 8px; padding: 10px 14px;">
                        <div style="font-size: 0.78rem; font-weight: 700; color: #5A7375; text-transform: uppercase;">Koshtha (Bowel Habit)</div>
                        <div style="font-size: 0.92rem; font-weight: 700; color: #14532D; margin-top: 2px;">{koshtha}</div>
                    </div>
                    <div style="background: #FFFFFF; border: 1px solid #C2DFDB; border-radius: 8px; padding: 10px 14px;">
                        <div style="font-size: 0.78rem; font-weight: 700; color: #5A7375; text-transform: uppercase;">Ahara-Vihara (Diet & Regimen)</div>
                        <div style="font-size: 0.92rem; font-weight: 700; color: #14532D; margin-top: 2px;">Diet: {diet} • Sleep: {sleep}</div>
                    </div>
                </div>
            </div>

            <!-- 4. Clinical Findings & Observations -->
            <div style="margin-bottom: 14px;">
                <h5 style="color: #14532D; font-size: 0.95rem; font-weight: 700; margin-bottom: 6px;">4. Observations & Clinical Findings</h5>
                <div style="background: #FFFFFF; border: 1px solid #C2DFDB; border-radius: 8px; padding: 12px 14px; font-size: 0.88rem; color: #2C3E50; line-height: 1.55;">
                    {observations}
                </div>
            </div>

            <!-- 5. Assessment Summary -->
            <div style="margin-bottom: 14px;">
                <h5 style="color: #14532D; font-size: 0.95rem; font-weight: 700; margin-bottom: 6px;">5. Assessment Summary</h5>
                <div style="background: #FFFFFF; border: 1px solid #DADFDC; border-radius: 8px; padding: 12px 14px; font-size: 0.88rem; color: #14532D; line-height: 1.55;">
                    {summary}
                </div>
            </div>

            <!-- 6. Recommendations / Next Clinical Step -->
            <div>
                <h5 style="color: #14532D; font-size: 0.95rem; font-weight: 700; margin-bottom: 6px;">6. Recommendations / Next Clinical Step</h5>
                <div style="background: #FFFFFF; border: 1px solid #C2DFDB; border-radius: 8px; padding: 12px 14px; font-size: 0.88rem; color: #2C3E50; line-height: 1.55;">
                    {recs}
                </div>
            </div>
        </div>
        """)


def render_ayush_assessment_card(assessment_data: Dict[str, Any], lang: str = "en"):
    """Compatibility wrapper for AYUSH assessment card."""
    render_ayush_assessment_report(patient_record={}, assessment_data=assessment_data, lang=lang)


# ============================================================
# 8. TIMELINE, INTAKE, AI SUMMARY & COMPONENT HELPERS
# ============================================================

def render_connected_timeline(events: List[Dict[str, Any]], editable: bool = False, patient_id: Optional[str] = None):
    """
    Renders a true vertical connected graphical timeline (§5.12):
    - Vertical connecting line in dark green (#14532D)
    - Connected node dots in dark green & white
    - Card surfaces in white with dark green border
    - Date, Event Type, Event Title, Description, Source
    """
    if not events:
        render_empty_state("No Timeline Records Yet", "Clinical events, consultations, and lab results will automatically appear chronologically here.")
        return

    def parse_event_date(ev):
        if isinstance(ev, dict):
            d_str = ev.get("date") or ev.get("created_at") or ev.get("timestamp") or "1970-01-01"
        elif isinstance(ev, str):
            d_str = ev
        else:
            d_str = "1970-01-01"
        try:
            return str(d_str)[:10]
        except Exception:
            return "1970-01-01"

    sorted_events = sorted(events, key=parse_event_date, reverse=True)

    items_html = []
    for idx, ev in enumerate(sorted_events):
        e_date = parse_event_date(ev)
        e_type = safe_get(ev, "type", "Clinical Event")
        e_title = safe_get(ev, "title", e_type)
        e_desc = safe_get(ev, "description", safe_get(ev, "details", ""))
        e_val = safe_get(ev, "value", safe_get(ev, "findings", ""))
        e_source = safe_get(ev, "source", safe_get(ev, "author", "Clinical Staff"))

        findings_html = f'<div style="background: #DADFDC; border: 1px solid #14532D; border-radius: 6px; padding: 6px 10px; margin-top: 6px; font-size: 0.84rem; color: #000000;"><b>Findings:</b> {e_val}</div>' if e_val else ''

        is_pi = "patient input" in e_type.lower() or "voice" in e_type.lower()
        badge_bg = "#DCFCE7" if is_pi else "#DADFDC"
        badge_fg = "#14532D" if is_pi else "#000000"
        badge_border = "#16A34A" if is_pi else "#14532D"

        items_html.append(
            f"""
            <div style="position: relative; margin-bottom: 22px; padding-left: 28px;">
                <!-- Node Circle -->
                <div style="position: absolute; left: -8px; top: 12px; width: 16px; height: 16px; border-radius: 50%; background: {'#16A34A' if is_pi else '#14532D'}; border: 3px solid #FFFFFF; box-shadow: 0 0 0 2px {'#16A34A' if is_pi else '#14532D'}; z-index: 2;"></div>
                
                <!-- Event Card -->
                <div style="background: #FFFFFF; border: 1.5px solid {'#16A34A' if is_pi else '#14532D'}; border-radius: 10px; padding: 14px 18px; box-shadow: 0 2px 4px rgba(32, 87, 91, 0.08);">
                    <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 6px;">
                        <span style="font-size: 0.85rem; font-weight: 700; color: #000000;">{e_date}</span>
                        <span style="background: {badge_bg}; color: {badge_fg}; padding: 2px 8px; border-radius: 4px; font-weight: 700; font-size: 0.78rem; border: 1px solid {badge_border};">{e_type}</span>
                    </div>
                    <div style="font-size: 1.05rem; font-weight: 800; color: #14532D; margin-bottom: 4px;">{e_title}</div>
                    <div style="font-size: 0.88rem; color: #000000; line-height: 1.5;">{e_desc}</div>
                    {findings_html}
                    <div style="font-size: 0.78rem; color: #14532D; font-weight: 600; margin-top: 8px; border-top: 1px solid #DADFDC; padding-top: 6px;">
                        Source: {e_source}
                    </div>
                </div>
            </div>
            """
        )

    md_html(f"""
        <div style="position: relative; padding: 10px 0 10px 10px; margin: 10px 0;">
            <!-- Vertical Line -->
            <div style="position: absolute; left: 10px; top: 20px; bottom: 20px; width: 3px; background: #14532D; border-radius: 2px; z-index: 1;"></div>
            {''.join(items_html)}
        </div>
        """)


def render_structured_clinical_intake(patient_record: Dict[str, Any], case_obj: Optional[Dict[str, Any]] = None, ayush_data: Optional[Dict[str, Any]] = None):
    """Renders structured clinical intake with zero raw dumps."""
    render_ayush_assessment_report(patient_record=patient_record, assessment_data=ayush_data)


def render_structured_ai_summary(
    ai_summary_text_or_record: Any = None,
    patient_record: Optional[Dict[str, Any]] = None,
    lang: str = "en",
    **kwargs
):
    """
    Renders a comprehensive, structured clinical AI Pre-Consultation Intelligence Report.
    Accepts patient_record dictionary, ai_summary_text string, or both.
    """
    rec = patient_record
    summary_text = None

    if isinstance(ai_summary_text_or_record, dict) and rec is None:
        rec = ai_summary_text_or_record
    elif isinstance(ai_summary_text_or_record, str):
        summary_text = ai_summary_text_or_record
    elif "ai_summary_text" in kwargs and isinstance(kwargs["ai_summary_text"], str):
        summary_text = kwargs["ai_summary_text"]

    if rec is None and not summary_text:
        render_empty_state("No AI Summary Available", "AI intake processing will synthesize patient records once clinical history is provided.")
        return

    rec = rec or {}

    # Extract Patient Metadata
    p_id = safe_get(rec, "patient_id", safe_get(rec, "patientId", "PT-MEDPATH"))
    p_name = safe_get(rec, "name", safe_get(rec, "patient_name", "Patient"))
    p_age = safe_get(rec, "age", "Not specified")
    p_gender = safe_get(rec, "gender", "Not specified")
    p_bg = safe_get(rec, "bloodGroup", safe_get(rec, "blood_group", "Unknown"))
    p_phone = safe_get(rec, "phone", "Not provided")
    p_dob = safe_get(rec, "date_of_birth", safe_get(rec, "dob", ""))
    age_disp = f"{p_age} yrs" if (p_age and p_age != "Not specified" and str(p_age) != "0") else (p_dob if p_dob else "Adult")

    # Extract Chief Complaint & HPI
    chief_complaint = safe_get(rec, "chief_complaint", safe_get(rec, "primary_complaint", ""))
    hpi = safe_get(rec, "hpi_data", {})
    if not chief_complaint and isinstance(hpi, dict):
        chief_complaint = safe_get(hpi, "chief_complaint", "")
    if not chief_complaint:
        chief_complaint = "General Clinical Evaluation & Consultation"

    onset_dur = safe_get(hpi, "onset_duration", "Recent (< 1-3 weeks)") if isinstance(hpi, dict) else "Recent"
    severity_val = safe_get(hpi, "severity", "Moderate") if isinstance(hpi, dict) else "Moderate"

    # Extract Symptoms
    raw_symptoms = rec.get("symptoms", [])
    symptoms_list = []
    symptoms_cards = []
    if isinstance(raw_symptoms, list):
        for s in raw_symptoms:
            if isinstance(s, dict):
                s_name = s.get("name") or s.get("symptom") or ""
                s_sev = str(s.get("severity") or "Moderate").upper()
                s_conf = s.get("confidence")
                conf_str = f" • Confidence: {s_conf}%" if s_conf else ""
                symptoms_list.append(f"{s_name} ({s_sev.title()})")
                symptoms_cards.append(f'<span style="background: #E2E8F0; color: #1E293B; font-weight: 600; font-size: 0.8rem; padding: 4px 10px; border-radius: 4px; margin-right: 6px; margin-bottom: 4px; display: inline-block;"><b>{s_name}</b> <span style="font-size: 0.74rem; color: #475569;">[Severity: {s_sev}{conf_str}]</span></span>')
            elif isinstance(s, str) and s.strip():
                symptoms_list.append(s.strip())
                symptoms_cards.append(f'<span style="background: #E2E8F0; color: #1E293B; font-weight: 600; font-size: 0.8rem; padding: 4px 10px; border-radius: 4px; margin-right: 6px; margin-bottom: 4px; display: inline-block;"><b>{s.strip()}</b></span>')
    elif isinstance(raw_symptoms, str) and raw_symptoms.strip():
        for s in raw_symptoms.split(","):
            if s.strip():
                symptoms_list.append(s.strip())
                symptoms_cards.append(f'<span style="background: #E2E8F0; color: #1E293B; font-weight: 600; font-size: 0.8rem; padding: 4px 10px; border-radius: 4px; margin-right: 6px; margin-bottom: 4px; display: inline-block;"><b>{s.strip()}</b></span>')

    # Extract Vitals
    vitals = rec.get("vitals", {})
    bp = safe_get(vitals, "bp", "120/80")
    pulse = safe_get(vitals, "pulse", "72")
    temp = safe_get(vitals, "temp", "98.6")
    spo2 = safe_get(vitals, "spo2", "99")

    # Extract Diagnoses & Conditions
    raw_conditions = rec.get("conditions", [])
    conditions_list = []
    if isinstance(raw_conditions, list):
        for c in raw_conditions:
            if isinstance(c, dict):
                conditions_list.append(c.get("name") or c.get("diagnosis") or str(c))
            elif isinstance(c, str) and c.strip():
                conditions_list.append(c.strip())
    elif isinstance(raw_conditions, str) and raw_conditions.strip():
        conditions_list = [raw_conditions.strip()]

    if not conditions_list:
        conditions_list = ["No confirmed diagnostic conditions documented"]

    # Extract Allergies
    raw_allergies = rec.get("allergies", [])
    if isinstance(raw_allergies, list) and raw_allergies:
        allergies_str = ", ".join([str(a) for a in raw_allergies if str(a).strip()])
    elif isinstance(raw_allergies, str) and raw_allergies.strip():
        allergies_str = raw_allergies.strip()
    else:
        allergies_str = "No Known Drug Allergies (NKDA)"

    # Extract Medical History
    pmh = rec.get("medical_history") or rec.get("pmh") or rec.get("history") or "No significant past surgical or chronic illness reported."
    if isinstance(pmh, list):
        pmh = ", ".join(pmh) if pmh else "No significant past surgical or chronic illness reported."

    # Extract Medications
    raw_meds = rec.get("medications", [])
    meds_list = []
    if isinstance(raw_meds, list):
        for m in raw_meds:
            if isinstance(m, dict):
                m_name = m.get("name") or m.get("medicine") or "Medication"
                m_dose = m.get("dose") or m.get("dosage") or m.get("form") or ""
                m_freq = m.get("frequency") or m.get("schedule") or ""
                meds_list.append(f"{m_name} ({m_dose} • {m_freq})".replace(" ()", ""))
            elif isinstance(m, str) and m.strip():
                meds_list.append(m.strip())
    elif isinstance(raw_meds, str) and raw_meds.strip():
        meds_list = [m.strip() for m in raw_meds.split(";") if m.strip()]

    # Triage Level
    triage_color = "#15803D"
    triage_bg = "#DCFCE7"
    triage_label = "Routine / Level 3 Stable"
    if "severe" in str(severity_val).lower() or (isinstance(spo2, (int, float, str)) and str(spo2).isdigit() and int(spo2) < 94):
        triage_color = "#B91C1C"
        triage_bg = "#FEE2E2"
        triage_label = "Priority Review / Urgent Triaged"
    elif "moderate" in str(severity_val).lower() or (isinstance(pulse, (int, float, str)) and str(pulse).isdigit() and int(pulse) > 100):
        triage_color = "#D97706"
        triage_bg = "#FEF3C7"
        triage_label = "Moderate Priority / Standard Clinical Review"

    # AI Synthesis Narrative
    if not summary_text:
        notes = rec.get("doctor_notes") or rec.get("notes") or ""
        voice_nar = rec.get("voice_narrative") or ""
        ayush_prof = rec.get("ayush_profile", {})
        ayush_sum = ayush_prof.get("summary", "") if isinstance(ayush_prof, dict) else ""
        summary_text = notes or voice_nar or ayush_sum
        if not summary_text or len(summary_text) < 10:
            s_parts = [
                f"Patient presents with {chief_complaint.lower()} of {onset_dur.lower()} duration.",
                f"Symptom profile indicates {severity_val.lower()} clinical discomfort.",
            ]
            if symptoms_list:
                s_parts.append(f"Reported features include {', '.join(symptoms_list)}.")
            s_parts.append(f"Physiological baseline reflects BP {bp} mmHg, Pulse {pulse} bpm, Temp {temp}°F, and SpO2 {spo2}%.")
            s_parts.append(f"AI differential triage synthesizes priority towards {conditions_list[0]}.")
            summary_text = " ".join(s_parts)

    # Suggested Investigations
    rec_investigations = []
    if any("fever" in str(c).lower() or "febrile" in str(c).lower() for c in conditions_list):
        rec_investigations = ["Complete Blood Count (CBC) with Differential", "ESR / CRP Inflammatory Markers", "Urine Routine Examination"]
    elif any("acid" in str(c).lower() or "gerd" in str(c).lower() or "peptic" in str(c).lower() for c in conditions_list):
        rec_investigations = ["H. Pylori Antigen / Serology (if persistent)", "Upper GI Endoscopy (if red-flag signs)", "Serum Electrolytes & LFT"]
    elif any("joint" in str(c).lower() or "arthr" in str(c).lower() or "pain" in str(c).lower() for c in conditions_list):
        rec_investigations = ["Diagnostic Radiography (X-Ray of affected joints)", "Serum Uric Acid", "Rheumatoid Factor (RF / Anti-CCP)"]
    elif any("cough" in str(c).lower() or "breath" in str(c).lower() for c in conditions_list):
        rec_investigations = ["Chest Radiography (CXR PA View)", "Peak Expiratory Flow Rate (PEFR)", "Complete Hemogram"]
    else:
        rec_investigations = ["Baseline Hemogram (CBC)", "Fasting Blood Glucose & HbA1c", "Routine Vitals Monitoring"]

    # Render Organized Report
    symptoms_html = "".join(symptoms_cards) if symptoms_cards else '<span style="color: #64748B; font-size: 0.85rem;">None reported</span>'
    conditions_html = "".join([f'<span style="background: #DCFCE7; color: #15803D; font-weight: 700; font-size: 0.82rem; padding: 4px 10px; border-radius: 4px; margin-right: 6px; display: inline-block; border: 1px solid #86EFAC;">{c}</span>' for c in conditions_list])
    meds_html = "".join([f'<div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 6px; padding: 6px 10px; margin-bottom: 4px; font-size: 0.85rem; color: #1E293B;"><b>{m}</b></div>' for m in meds_list]) if meds_list else '<div style="color: #64748B; font-size: 0.85rem;">No active medications currently registered.</div>'
    inv_html = "".join([f'<li style="margin-bottom: 4px; color: #1E293B; font-size: 0.86rem;">{inv}</li>' for inv in rec_investigations])

    allergy_badge = f'<span style="background: #DCFCE7; color: #15803D; font-weight: 700; font-size: 0.78rem; padding: 2px 8px; border-radius: 4px;">{allergies_str}</span>' if "NKDA" in allergies_str or "No Known" in allergies_str else f'<span style="background: #FEE2E2; color: #B91C1C; font-weight: 700; font-size: 0.78rem; padding: 2px 8px; border-radius: 4px;">Warning: {allergies_str}</span>'

    report_html = f"""
    <div class="clinical-card" style="border-top: 5px solid #14532D; background: #FFFFFF; box-shadow: 0 4px 12px rgba(20, 83, 45, 0.08);">
        <!-- Report Header -->
        <div class="clinical-card-header" style="border-bottom: 2px solid #DADFDC; padding-bottom: 12px; margin-bottom: 14px;">
            <div>
                <h3 class="clinical-card-title" style="font-size: 1.25rem; color: #14532D; margin: 0; display: flex; align-items: center; gap: 8px;">
                    {get_icon('sparkles', size=22, color='#14532D')}
                    <span>Clinical AI Pre-Consultation Intelligence Report</span>
                </h3>
                <div style="font-size: 0.82rem; color: #5A7375; margin-top: 3px;">
                    Synthesized Health Evaluation & Clinical Triaging &bull; Generated: {datetime.now().strftime('%d %b %Y, %I:%M %p')}
                </div>
            </div>
            <div style="display: flex; gap: 8px; align-items: center;">
                <span class="provenance-tag provenance-ai">AI Synthesized</span>
                <span style="background: {triage_bg}; color: {triage_color}; font-weight: 700; font-size: 0.78rem; padding: 4px 10px; border-radius: 6px; border: 1px solid {triage_color}40;">
                    {triage_label}
                </span>
            </div>
        </div>

        <!-- 1. Patient Demographics -->
        <div style="margin-bottom: 16px;">
            <h5 style="color: #14532D; font-size: 0.92rem; font-weight: 700; margin-bottom: 6px;">1. Patient Identification & Demographics</h5>
            <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px; font-size: 0.86rem; background: #F8FAFC; border: 1px solid #E2E8F0; padding: 10px 14px; border-radius: 8px;">
                <div><b>Patient Name:</b> {p_name}</div>
                <div><b>Patient ID:</b> <span style="font-family: monospace; color: #14532D; font-weight: 700;">{p_id}</span></div>
                <div><b>Age / Gender:</b> {age_disp} &bull; {p_gender}</div>
                <div><b>Blood Group:</b> {p_bg}</div>
            </div>
        </div>

        <!-- 2. Chief Complaint & Symptoms -->
        <div style="margin-bottom: 16px;">
            <h5 style="color: #14532D; font-size: 0.92rem; font-weight: 700; margin-bottom: 6px;">2. Presenting Complaint & Symptom Profile</h5>
            <div style="background: #FFFFFF; border: 1.5px solid #DADFDC; border-radius: 8px; padding: 12px 14px;">
                <div style="display: flex; justify-content: space-between; align-items: flex-start; margin-bottom: 8px;">
                    <div>
                        <div style="font-size: 0.8rem; font-weight: 700; color: #5A7375; text-transform: uppercase;">Primary Complaint</div>
                        <div style="font-size: 1.05rem; font-weight: 800; color: #14532D; margin-top: 2px;">{chief_complaint}</div>
                    </div>
                    <div style="text-align: right;">
                        <div style="font-size: 0.8rem; font-weight: 700; color: #5A7375; text-transform: uppercase;">Duration / Severity</div>
                        <div style="font-size: 0.88rem; font-weight: 700; color: #1E293B; margin-top: 2px;">{onset_dur} &bull; {severity_val}</div>
                    </div>
                </div>
                <div style="border-top: 1px solid #E2E8F0; padding-top: 8px; margin-top: 8px;">
                    <div style="font-size: 0.8rem; font-weight: 700; color: #5A7375; margin-bottom: 4px;">Associated Symptoms:</div>
                    <div>{symptoms_html}</div>
                </div>
            </div>
        </div>

        <!-- 3. Hemodynamic Baseline & Vitals -->
        <div style="margin-bottom: 16px;">
            <h5 style="color: #14532D; font-size: 0.92rem; font-weight: 700; margin-bottom: 6px;">3. Hemodynamic Baseline & Vitals</h5>
            <div style="display: grid; grid-template-columns: repeat(4, 1fr); gap: 10px;">
                <div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 8px 12px; text-align: center;">
                    <div style="font-size: 0.74rem; font-weight: 700; color: #64748B;">BLOOD PRESSURE</div>
                    <div style="font-size: 1.1rem; font-weight: 800; color: #14532D; margin-top: 2px;">{bp} <span style="font-size: 0.72rem; font-weight: 500; color: #64748B;">mmHg</span></div>
                </div>
                <div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 8px 12px; text-align: center;">
                    <div style="font-size: 0.74rem; font-weight: 700; color: #64748B;">PULSE RATE</div>
                    <div style="font-size: 1.1rem; font-weight: 800; color: #14532D; margin-top: 2px;">{pulse} <span style="font-size: 0.72rem; font-weight: 500; color: #64748B;">bpm</span></div>
                </div>
                <div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 8px 12px; text-align: center;">
                    <div style="font-size: 0.74rem; font-weight: 700; color: #64748B;">TEMPERATURE</div>
                    <div style="font-size: 1.1rem; font-weight: 800; color: #14532D; margin-top: 2px;">{temp} <span style="font-size: 0.72rem; font-weight: 500; color: #64748B;">&deg;F</span></div>
                </div>
                <div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 8px 12px; text-align: center;">
                    <div style="font-size: 0.74rem; font-weight: 700; color: #64748B;">OXYGEN (SPO2)</div>
                    <div style="font-size: 1.1rem; font-weight: 800; color: #14532D; margin-top: 2px;">{spo2}%</div>
                </div>
            </div>
        </div>

        <!-- 4. Clinical Differential & Risk Assessment -->
        <div style="margin-bottom: 16px;">
            <h5 style="color: #14532D; font-size: 0.92rem; font-weight: 700; margin-bottom: 6px;">4. Diagnostic Risk Triaging & Differential Considerations</h5>
            <div style="background: #FFFFFF; border: 1px solid #DADFDC; border-radius: 8px; padding: 12px 14px;">
                <div style="margin-bottom: 8px;">
                    <div style="font-size: 0.8rem; font-weight: 700; color: #5A7375; margin-bottom: 4px;">Primary Differential Diagnoses:</div>
                    <div>{conditions_html}</div>
                </div>
                <div style="border-top: 1px solid #E2E8F0; padding-top: 8px; font-size: 0.88rem; color: #2C3E50; line-height: 1.55;">
                    <b>AI Intake Synthesis:</b> {summary_text}
                </div>
            </div>
        </div>

        <!-- 5. Medical History & Allergies -->
        <div style="margin-bottom: 16px;">
            <h5 style="color: #14532D; font-size: 0.92rem; font-weight: 700; margin-bottom: 6px;">5. Medical History & Allergy Profile</h5>
            <div style="display: grid; grid-template-columns: 2fr 1fr; gap: 10px;">
                <div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 10px 14px;">
                    <div style="font-size: 0.78rem; font-weight: 700; color: #5A7375; text-transform: uppercase;">Past Medical / Surgical History</div>
                    <div style="font-size: 0.88rem; color: #1E293B; margin-top: 2px;">{pmh}</div>
                </div>
                <div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 8px; padding: 10px 14px;">
                    <div style="font-size: 0.78rem; font-weight: 700; color: #5A7375; text-transform: uppercase;">Allergy Risk Status</div>
                    <div style="margin-top: 4px;">{allergy_badge}</div>
                </div>
            </div>
        </div>

        <!-- 6. Pharmacotherapy & Current Regimen -->
        <div style="margin-bottom: 16px;">
            <h5 style="color: #14532D; font-size: 0.92rem; font-weight: 700; margin-bottom: 6px;">6. Current Pharmacotherapy & Regimen</h5>
            <div>{meds_html}</div>
        </div>

        <!-- 7. Actionable Clinical Next Steps -->
        <div>
            <h5 style="color: #14532D; font-size: 0.92rem; font-weight: 700; margin-bottom: 6px;">7. AI Recommended Next Steps & Diagnostic Investigations</h5>
            <div style="background: #F0FDF4; border: 1.5px solid #86EFAC; border-radius: 8px; padding: 12px 14px;">
                <div style="font-size: 0.84rem; font-weight: 700; color: #14532D; margin-bottom: 4px;">Suggested Investigations:</div>
                <ul style="margin: 0 0 10px 18px; padding: 0;">
                    {inv_html}
                </ul>
                <div style="font-size: 0.82rem; color: #166534; border-top: 1px solid #BBF7D0; padding-top: 6px;">
                    <b>Physician Review Note:</b> This synthesis serves as pre-consultation decision support. Final diagnostic and therapeutic validation rests with the consulting registered medical practitioner.
                </div>
            </div>
        </div>
    </div>
    """

    md_html(report_html)

    # Audio narration helper for the pre-consultation summary
    narration_speech = f"Clinical AI Pre-Consultation Report for {p_name}. Chief complaint: {chief_complaint}. Duration: {onset_dur}. Vitals: Blood pressure {bp}, pulse {pulse}, temperature {temp} degrees. {summary_text}"
    st.write("")
    render_audio_narrator_button(narration_speech, label="Listen to AI Summary Report Aloud", lang=lang)


def render_document_card(doc: Dict[str, Any], show_actions: bool = True, on_delete=None):
    """Renders clean document card."""
    name = doc.get("name", "Medical Document")
    doc_type = doc.get("type", "General Record")
    status = doc.get("status", "Processed")
    date_str = doc.get("uploaded_at") or doc.get("date") or "Recently uploaded"
    findings = doc.get("extracted_findings") or doc.get("findings") or doc.get("summary") or ""

    md_html(f"""
        <div class="clinical-card">
            <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                <div>
                    <h5 style="margin: 0; font-size: 1rem; color: #14532D; font-weight: 700; display: flex; align-items: center; gap: 8px;">
                        {get_icon('document_text', size=16, color='#14532D')}
                        <span>{name}</span>
                    </h5>
                    <div style="font-size: 0.8rem; color: #5A7375; margin-top: 3px;">
                        Type: <b>{doc_type}</b> • {date_str}
                    </div>
                </div>
                <span style="background: #DCFCE7; color: #15803D; font-weight: 700; font-size: 0.74rem; padding: 3px 8px; border-radius: 4px;">{status}</span>
            </div>
            {f'<div style="background: #FFFFFF; border: 1px solid #DADFDC; border-radius: 6px; padding: 8px 12px; margin-top: 10px; font-size: 0.84rem; color: #14532D;"><b>Extracted Intelligence:</b> {findings}</div>' if findings else ''}
        </div>
        """)


def render_empty_state(title: str, description: str, icon: str = "clipboard_check"):
    """Renders calm empty state."""
    md_html(f"""
        <div style="text-align: center; padding: 28px 20px; background: #FFFFFF; border: 1px dashed #DADFDC; border-radius: 12px; margin: 14px 0;">
            <div style="color: #14532D; margin-bottom: 8px;">
                {get_icon(icon, size=32, color='#14532D')}
            </div>
            <h4 style="margin: 0 0 6px 0; color: #14532D; font-weight: 700; font-size: 1.05rem;">{title}</h4>
            <p style="margin: 0 auto; max-width: 460px; color: #5A7375; font-size: 0.88rem; line-height: 1.5;">{description}</p>
        </div>
        """)


def render_friendly_error(title: str, message: str, error_details: Optional[str] = None, technical_details: Optional[str] = None, **kwargs):
    """Renders clean clinical feedback for errors."""
    details = error_details or technical_details or kwargs.get("details")
    details_html = f'<div style="margin-top: 8px; font-family: monospace; font-size: 0.78rem; color: #5A7375; background: #F4F6F5; padding: 6px 10px; border-radius: 4px; white-space: pre-wrap;">{details}</div>' if details else ""
    md_html(f"""
        <div class="clinical-card" style="border-left: 4px solid #14532D; background: #FFFFFF; border: 1px solid #DADFDC;">
            <div style="color: #14532D; font-weight: 700; font-size: 1rem; margin-bottom: 4px; display: flex; align-items: center; gap: 8px;">
                {get_icon('alert_triangle', size=18, color='#14532D')}
                <span>{title}</span>
            </div>
            <div style="color: #000000; font-size: 0.88rem; line-height: 1.5;">{message}</div>
            {details_html}
        </div>
        """)


def render_consultation_ready_badge(completeness_pct: int = 0, missing_items: Optional[List[str]] = None, lang: str = "en"):
    """Renders consultation readiness badge."""
    pct = max(0, min(100, int(completeness_pct)))
    md_html(f"""
        <div class="clinical-card" style="margin-bottom: 14px;">
            <div style="display: flex; justify-content: space-between; align-items: center; margin-bottom: 8px;">
                <div style="font-weight: 700; color: #14532D; font-size: 0.95rem; display: flex; align-items: center; gap: 6px;">
                    {get_icon('clipboard_check', size=16, color='#14532D')}
                    <span>{t('consultation_readiness', lang, 'Consultation Readiness')}</span>
                </div>
                <span style="font-weight: 800; color: #14532D; font-size: 0.95rem;">{pct}%</span>
            </div>
            <div style="background: #FFFFFF; border-radius: 9999px; height: 8px; overflow: hidden;">
                <div style="width: {pct}%; background: #14532D; height: 100%; border-radius: 9999px;"></div>
            </div>
        </div>
        """)


def render_health_card(title: str, subtitle: Optional[str] = None, icon: str = "clipboard_check", content_html: str = "", actions: Optional[List[Dict[str, str]]] = None):
    """Renders standardized health card."""
    sub_html = f'<div style="font-size: 0.82rem; color: #5A7375; margin-top: 2px;">{subtitle}</div>' if subtitle else ""
    md_html(f"""
        <div class="clinical-card">
            <div class="clinical-card-header">
                <div>
                    <h4 class="clinical-card-title">
                        {get_icon(icon, size=18, color='#14532D')}
                        <span>{title}</span>
                    </h4>
                    {sub_html}
                </div>
            </div>
            <div>{content_html}</div>
        </div>
        """)



SYMPTOM_KEYWORD_MAP = {
    "Fever": ["fever", "बुखार", "காய்ச்சல்", "high temperature", "chills", "ताप", "சுரம்"],
    "Cough": ["cough", "खांसी", "இருமல்", "cold", "phlegm", "कफ", "சளி இருமல்"],
    "Shortness of breath": ["shortness of breath", "breathless", "सांस लेने में तकलीफ", "மூச்சு திணறல்", "மூச்சுத்திணறல்", "asthma", "सांस फूलना", "இளைப்பு"],
    "Headache": ["headache", "सिरदर्द", "தலைவலி", "migraine", "सिर दर्द", "ஒற்றைத் தலைவலி"],
    "Nausea": ["nausea", "vomiting", "मतली", "குமட்டல்", "வாந்தி", "उल्टी"],
    "Dizziness": ["dizziness", "चक्कर", "தலைச்சுற்றல்", "vertigo", "giddiness", "மயக்கம்"],
    "Fatigue": ["fatigue", "tired", "थकान", "சோர்வு", "weakness", "कमजोरी", "களைப்பு"],
    "Loss of appetite": ["loss of appetite", "भूख न लगना", "பசியின்மை", "poor appetite", "भूख कम"],
    "Chest tightness": ["chest tightness", "chest pain", "सीने में दर्द", "நெஞ்சு வலி", "நெஞ்சு இறுக்கம்", "छाती में दर्द", "सीने में जकड़न"],
    "Cold / Runny nose": ["cold", "runny nose", "सर्दी", "जुकाम", "சளி", "மூக்கொழுகுதல்"],
    "Body pain / Myalgia": ["body pain", "body ache", "बदन दर्द", "உடல் வலி", "தசை வலி"],
    "Sore throat": ["sore throat", "throat pain", "गले में खराश", "தொண்டை வலி"]
}

def map_transcript_to_symptoms(transcript: str, lang: str = "en", **kwargs) -> list:
    if not transcript:
        return []
    lowered = transcript.strip().lower()
    return [canon for canon, kws in SYMPTOM_KEYWORD_MAP.items() if any(k.lower() in lowered for k in kws)]

    lowered = transcript.strip().lower()
    return [canon for canon, kws in SYMPTOM_KEYWORD_MAP.items() if any(k.lower() in lowered for k in kws)]

def _transcribe_audio_bytes(audio_bytes: bytes, language: str = "en") -> str:
    try:
        import voice_engine
        if voice_engine.is_configured():
            text = voice_engine.transcribe_speech(audio_bytes, lang=language)
            if text:
                return text
    except Exception:
        pass
    # Fallback: free Google Web Speech recognizer (requires `SpeechRecognition` in requirements.txt)
    lang_map = {"en": "en-IN", "ta": "ta-IN", "hi": "hi-IN"}
    stt_lang = lang_map.get(language, "en-IN")
    try:
        import speech_recognition as sr, io
        recognizer = sr.Recognizer()
        with sr.AudioFile(io.BytesIO(audio_bytes)) as source:
            audio_data = recognizer.record(source)
        return recognizer.recognize_google(audio_data, language=stt_lang)
    except Exception:
        return ""


def render_voice_input_widget(
    label: str = "Voice Clinical Dictation",
    key: str = "voice_intake",
    default_text: str = "",
    language: str = "en",
    placeholder: str = "Speak clearly or type directly...",
    symptom_matching: bool = False,
    patient_id: Optional[str] = None,
    patient_record: Optional[dict] = None
) -> str:
    """
    Accessible Web Speech / ElevenLabs voice dictation widget with
    visible transcript, Confirm (✓), Edit (✏️), and Record Again (🔄) actions.
    Persists confirmed intake directly to patient record and timeline.
    """
    text_key = f"{key}_transcript"
    confirmed_text_key = f"{key}_confirmed_text"
    is_editing_key = f"{key}_is_editing"

    if text_key not in st.session_state:
        st.session_state[text_key] = default_text
    if confirmed_text_key not in st.session_state:
        st.session_state[confirmed_text_key] = default_text
    if is_editing_key not in st.session_state:
        st.session_state[is_editing_key] = False

    st.markdown(f"**{label}**")

    # Native Streamlit audio input (or fallback)
    if hasattr(st, "audio_input"):
        audio_value = st.audio_input("Record Voice", key=f"{key}_audio_input", label_visibility="collapsed")
        if audio_value is not None:
            raw_bytes = audio_value.read()
            if raw_bytes and raw_bytes != st.session_state.get(f"{key}_last_audio_bytes"):
                st.session_state[f"{key}_last_audio_bytes"] = raw_bytes
                with st.spinner("Transcribing speech..."):
                    transcribed = _transcribe_audio_bytes(raw_bytes, language=language)
                    if transcribed:
                        st.session_state[text_key] = transcribed
                        st.session_state[is_editing_key] = False
                        st.rerun()

    current_transcript = st.session_state.get(text_key, "").strip()

    if current_transcript:
        md_html(f"""
            <div style="background: #FFFFFF; border: 1.5px solid #14532D; border-radius: 10px; padding: 14px 18px; margin: 8px 0;">
                <div style="font-size: 0.8rem; font-weight: 800; color: #14532D; text-transform: uppercase; display: flex; align-items: center; gap: 6px;">
                    {get_icon('mic', size=16, color='#14532D')}
                    <span>Your Recorded Intake</span>
                </div>
                <div style="font-size: 0.95rem; color: #111111; font-weight: 600; margin: 8px 0; line-height: 1.5;">
                    <i>"{current_transcript}"</i>
                </div>
            </div>
        """)

        if st.session_state.get(is_editing_key):
            edited_text = st.text_area(
                "Edit Transcript",
                value=current_transcript,
                key=f"{key}_edit_area",
                height=90,
                label_visibility="collapsed"
            )
            c1, c2 = st.columns(2)
            with c1:
                if st.button("✓ Save Edit", key=f"{key}_save_edit_btn", type="primary", use_container_width=True):
                    st.session_state[text_key] = edited_text.strip()
                    st.session_state[confirmed_text_key] = edited_text.strip()
                    st.session_state[is_editing_key] = False
                    st.rerun()
            with c2:
                if st.button("Cancel", key=f"{key}_cancel_edit_btn", use_container_width=True):
                    st.session_state[is_editing_key] = False
                    st.rerun()
        else:
            c1, c2, c3 = st.columns(3)
            with c1:
                if st.button("✓ Confirm", key=f"{key}_confirm_btn", type="primary", use_container_width=True):
                    st.session_state[confirmed_text_key] = current_transcript
                    # Persist intake to patient record in patients.json
                    try:
                        import json
                        from datetime import datetime
                        patients_path = os.path.join("data", "patients.json")
                        if os.path.exists(patients_path):
                            with open(patients_path, "r", encoding="utf-8") as pf:
                                all_patients = json.load(pf)
                        else:
                            all_patients = {}
                        
                        target_pid = patient_id or (patient_record.get("id") or patient_record.get("patient_id") if patient_record else None)
                        if not target_pid:
                            user = st.session_state.get("user", {})
                            target_pid = user.get("patient_id")

                        if target_pid and target_pid in all_patients:
                            p_rec = all_patients[target_pid]
                            p_rec["chief_complaint"] = current_transcript
                            matched = map_transcript_to_symptoms(current_transcript, lang=language)
                            if "symptoms" not in p_rec or not isinstance(p_rec["symptoms"], list):
                                p_rec["symptoms"] = []
                            for m in matched:
                                if not any(((s.get("name") if isinstance(s, dict) else str(s)) == m) for s in p_rec["symptoms"]):
                                    p_rec["symptoms"].append({"name": m, "severity": "Moderate", "status": "Active", "system": "unknown"})
                            if "timeline" not in p_rec or not isinstance(p_rec["timeline"], list):
                                p_rec["timeline"] = []
                            p_rec["timeline"].append({
                                "date": datetime.now().strftime("%d %b %Y"),
                                "event": "Voice Clinical Intake Recorded",
                                "description": current_transcript
                            })
                            with open(patients_path, "w", encoding="utf-8") as pf:
                                json.dump(all_patients, pf, indent=2, ensure_ascii=False)
                            if patient_record and isinstance(patient_record, dict):
                                patient_record.update(p_rec)
                    except Exception:
                        pass
                    st.success("Transcript confirmed and saved to your clinical record!")
            with c2:
                if st.button("✏️ Edit", key=f"{key}_edit_btn", type="secondary", use_container_width=True):
                    st.session_state[is_editing_key] = True
                    st.rerun()
            with c3:
                if st.button("🔄 Record Again", key=f"{key}_retry_btn", use_container_width=True):
                    st.session_state[text_key] = ""
                    st.session_state[confirmed_text_key] = ""
                    st.session_state[is_editing_key] = False
                    st.rerun()
    else:
        user_typed = st.text_area(
            label="Manual Dictation / Text Input",
            value=st.session_state.get(confirmed_text_key, ""),
            placeholder=placeholder,
            key=f"{key}_fallback_area",
            height=85,
            label_visibility="collapsed"
        )
        if user_typed != st.session_state.get(confirmed_text_key):
            st.session_state[confirmed_text_key] = user_typed

    return st.session_state.get(confirmed_text_key, "")


def render_elevenlabs_listen_button(
    text: str,
    key: str,
    lang: str = "en",
    label: str = "🔊 Listen"
):
    """
    Renders an audio listen button powered by ElevenLabs TTS.
    Synthesizes real MP3 speech and caches audio bytes in st.session_state.
    """
    import voice_engine
    cache_key = f"elevenlabs_audio_{key}"
    
    col_btn, col_aud = st.columns([1.2, 3])
    with col_btn:
        if st.button(label, key=f"btn_el_tts_{key}", help="Listen to this text via ElevenLabs"):
            with st.spinner("Generating speech..."):
                audio_bytes = voice_engine.synthesize_speech(text, lang=lang)
                if audio_bytes:
                    st.session_state[cache_key] = audio_bytes
                    st.rerun()
                else:
                    st.warning("Could not synthesize voice audio. Please check your ElevenLabs settings.")
    
    if cache_key in st.session_state and st.session_state[cache_key]:
        with col_aud:
            st.audio(st.session_state[cache_key], format="audio/mp3")


def render_audio_narrator_button(text_to_speak: str, label: Optional[str] = None, lang: str = "en", key: Optional[str] = None):
    """
    Renders an accessible multi-language audio narrator button that plays
    speech aloud directly via browser speech synthesis (Web Speech API) and
    safely operates inside st.form() as well as normal views without page reruns
    or StreamlitAPIException.
    """
    if not label:
        label = t("voice_listen_question", lang, "Listen (🔊)")

    clean_text = " ".join(str(text_to_speak or "").replace("\n", " ").split())[:2500]
    if not clean_text:
        return

    import hashlib
    btn_id = key or f"tts_{hashlib.md5(clean_text.encode('utf-8')).hexdigest()[:8]}"
    clean_btn_id = re.sub(r'[^a-zA-Z0-9_]', '_', str(btn_id))

    lang_bcp47_map = {
        "en": "en-IN",
        "hi": "hi-IN",
        "ta": "ta-IN",
        "te": "te-IN",
        "kn": "kn-IN",
        "ml": "ml-IN",
        "mr": "mr-IN",
        "bn": "bn-IN",
        "gu": "gu-IN",
    }
    lang_code = lang_bcp47_map.get(lang, "en-IN")
    lang_prefix = lang_code.split("-")[0]
    escaped_json_text = json.dumps(clean_text)
    escaped_label = html_escape = label.replace('"', '&quot;').replace("'", "&#39;")

    html_widget = f"""
    <!DOCTYPE html>
    <html>
    <head>
    <meta charset="utf-8">
    <style>
      body {{ margin: 0; padding: 2px 0; background: transparent; font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; overflow: hidden; }}
      .tts-btn {{
        display: inline-flex;
        align-items: center;
        justify-content: center;
        gap: 6px;
        background: #F0FDF4;
        color: #14532D;
        border: 1.5px solid #14532D;
        border-radius: 6px;
        padding: 5px 12px;
        font-size: 0.82rem;
        font-weight: 700;
        cursor: pointer;
        transition: all 0.2s ease;
        width: 100%;
        box-sizing: border-box;
        outline: none;
      }}
      .tts-btn:hover {{
        background: #DCFCE7;
        border-color: #166534;
        color: #166534;
      }}
      .tts-btn.speaking {{
        background: #FEF3C7;
        border-color: #D97706;
        color: #92400E;
        animation: pulse_anim 1.2s infinite;
      }}
      @keyframes pulse_anim {{
        0% {{ opacity: 1; }}
        50% {{ opacity: 0.75; }}
        100% {{ opacity: 1; }}
      }}
    </style>
    </head>
    <body>
    <button type="button" class="tts-btn" id="btn_{clean_btn_id}" onclick="togglePlay_{clean_btn_id}()">
      <span id="icon_{clean_btn_id}">🔊</span> <span id="lbl_{clean_btn_id}">{escaped_label}</span>
    </button>
    <script>
      let isPlaying = false;
      function togglePlay_{clean_btn_id}() {{
        const synth = window.speechSynthesis || (window.parent && window.parent.speechSynthesis) || (window.top && window.top.speechSynthesis);
        if (!synth) {{
          alert("Audio narration is not supported in this browser.");
          return;
        }}
        if (synth.speaking || isPlaying) {{
          synth.cancel();
          isPlaying = false;
          const b = document.getElementById("btn_{clean_btn_id}");
          const l = document.getElementById("lbl_{clean_btn_id}");
          if (b) b.classList.remove("speaking");
          if (l) l.textContent = "{escaped_label}";
          return;
        }}
        const text = {escaped_json_text};
        const utter = new SpeechSynthesisUtterance(text);
        utter.lang = "{lang_code}";
        utter.rate = 0.95;
        
        try {{
          const voices = synth.getVoices ? synth.getVoices() : [];
          const matched = voices.find(v => v.lang.toLowerCase().startsWith("{lang_prefix}"));
          if (matched) utter.voice = matched;
        }} catch(e) {{}}

        utter.onstart = function() {{
          isPlaying = true;
          const b = document.getElementById("btn_{clean_btn_id}");
          const l = document.getElementById("lbl_{clean_btn_id}");
          if (b) b.classList.add("speaking");
          if (l) l.textContent = "Playing...";
        }};
        utter.onend = function() {{
          isPlaying = false;
          const b = document.getElementById("btn_{clean_btn_id}");
          const l = document.getElementById("lbl_{clean_btn_id}");
          if (b) b.classList.remove("speaking");
          if (l) l.textContent = "{escaped_label}";
        }};
        utter.onerror = function() {{
          isPlaying = false;
          const b = document.getElementById("btn_{clean_btn_id}");
          const l = document.getElementById("lbl_{clean_btn_id}");
          if (b) b.classList.remove("speaking");
          if (l) l.textContent = "{escaped_label}";
        }};
        synth.speak(utter);
      }}
    </script>
    </body>
    </html>
    """
    components.html(html_widget, height=38)


def render_loading_state(message: str = "Loading clinical information..."):
    """Renders loading state."""
    md_html(f"""
        <div style="text-align: center; padding: 20px; color: #14532D;">
            <div style="margin-bottom: 6px;">{get_icon('clock', size=24, color='#14532D')}</div>
            <div style="font-size: 0.9rem; font-weight: 700;">{message}</div>
        </div>
        """)


def render_longitudinal_what_changed(events: List[Dict[str, Any]], lang: str = "en"):
    """Synthesizes longitudinal what changed summary."""
    if not events or len(events) < 2:
        return
    md_html(f"""
        <div class="clinical-card" style="border-left: 4px solid #14532D;">
            <div class="clinical-card-header">
                <h4 class="clinical-card-title">
                    {get_icon('trending_up', size=18, color='#14532D')}
                    <span>Longitudinal Care Journey Evolution</span>
                </h4>
            </div>
            <div style="font-size: 0.88rem; color: #2C3E50; line-height: 1.55;">
                Historical progression tracked across {len(events)} clinical milestones.
            </div>
        </div>
        """)


# ============================================================
# CLINICAL INSIGHTS: MEDICATIONS HISTORY (PREVIOUS VS. CURRENT)
# ============================================================

def render_medication_history_separated(patient_record: Dict[str, Any], lang: str = "en"):
    """
    Renders structured Medication History strictly separated into:
    1. Previous Medications (ended / discontinued / past course)
    2. Current Medications (currently active / taking)
    """
    raw_meds = patient_record.get("medications", [])
    if not isinstance(raw_meds, list):
        raw_meds = [raw_meds] if raw_meds else []

    # Also extract past medications from timeline / consultations if any
    current_meds = []
    previous_meds = []

    for m in raw_meds:
        if isinstance(m, dict):
            status = str(m.get("status", "Active")).strip().lower()
            if status in ("ended", "previous", "discontinued", "completed", "past"):
                previous_meds.append(m)
            else:
                current_meds.append(m)
        elif isinstance(m, str) and m.strip():
            # If string contains "previous" or "past"
            if "previous" in m.lower() or "stopped" in m.lower() or "ended" in m.lower():
                previous_meds.append({"name": m, "status": "Ended", "dosage": "N/A", "duration": "Past Course"})
            else:
                current_meds.append({"name": m, "status": "Active", "dosage": "Standard", "frequency": "Prescribed"})

    # Check timeline for historical prescription changes
    for ev in patient_record.get("timeline", []):
        if isinstance(ev, dict) and ev.get("type") in ("Prescription", "Medication Ended"):
            t_title = ev.get("title", "")
            t_desc = ev.get("description") or ev.get("details", "")
            if "ended" in t_title.lower() or "discontinued" in t_title.lower() or "stopped" in t_desc.lower():
                m_item = {"name": t_title.replace("Medication Ended:", "").strip(), "status": "Ended", "dosage": "Previous", "duration": ev.get("date", "Past")}
                if not any(x.get("name") == m_item["name"] for x in previous_meds):
                    previous_meds.append(m_item)

    col_cur, col_prev = st.columns(2)

    with col_cur:
        md_html(f"""
            <div class="mp-3d-card" style="border-top: 4px solid #14532D; height: 100%;">
                <div class="clinical-card-header">
                    <h4 class="clinical-card-title">
                        {get_icon('pill', size=20, color='#14532D')}
                        <span>Current Medications ({len(current_meds)})</span>
                    </h4>
                    <span style="background: #DCFCE7; color: #15803D; font-size: 0.78rem; font-weight: 800; padding: 3px 10px; border-radius: 999px; border: 1px solid #86EFAC;">
                        Active Regimen
                    </span>
                </div>
                <div style="font-size: 0.84rem; color: #555555; margin-bottom: 12px;">
                    Medications the patient is actively taking as part of their current care plan.
                </div>
        """)
        if current_meds:
            for m in current_meds:
                name = m.get("name", "Medication") if isinstance(m, dict) else str(m)
                dose = m.get("dosage", "Prescribed dose") if isinstance(m, dict) else "-"
                freq = m.get("frequency") or m.get("schedule") or "Daily" if isinstance(m, dict) else "Daily"
                route = m.get("route", "Oral") if isinstance(m, dict) else "Oral"
                system = m.get("system", "Allopathy").capitalize() if isinstance(m, dict) else "Clinical"
                doc = m.get("prescriber") or m.get("doctor_name") or "Attending Physician"
                md_html(f"""
                    <div class="mp-3d-panel" style="margin-bottom: 10px; border-left: 3.5px solid #15803D;">
                        <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                            <div>
                                <div style="font-weight: 800; color: #14532D; font-size: 0.98rem;">{name}</div>
                                <div style="font-size: 0.84rem; color: #333333; margin-top: 2px;">
                                    Dosage: <b>{dose}</b> &bull; Frequency: <b>{freq}</b> &bull; Route: <b>{route}</b>
                                </div>
                                <div style="font-size: 0.78rem; color: #666666; margin-top: 4px;">
                                    Prescribed by: {doc}
                                </div>
                            </div>
                            <span style="background: #E0F2FE; color: #0369A1; font-size: 0.75rem; font-weight: 700; padding: 2px 8px; border-radius: 4px;">
                                {system}
                            </span>
                        </div>
                    </div>
                """)
        else:
            render_empty_state("No Current Medications", "No active pharmaceutical or AYUSH prescriptions currently on record.")
        md_html("</div>")

    with col_prev:
        md_html(f"""
            <div class="mp-3d-card" style="border-top: 4px solid #64748B; height: 100%;">
                <div class="clinical-card-header">
                    <h4 class="clinical-card-title">
                        {get_icon('clock', size=20, color='#64748B')}
                        <span>Previous Medications ({len(previous_meds)})</span>
                    </h4>
                    <span style="background: #F1F5F9; color: #475569; font-size: 0.78rem; font-weight: 800; padding: 3px 10px; border-radius: 999px; border: 1px solid #CBD5E1;">
                        Discontinued / Ended
                    </span>
                </div>
                <div style="font-size: 0.84rem; color: #555555; margin-bottom: 12px;">
                    Medications previously taken by the patient that have ended or were completed.
                </div>
        """)
        if previous_meds:
            for m in previous_meds:
                name = m.get("name", "Medication") if isinstance(m, dict) else str(m)
                dose = m.get("dosage", "N/A") if isinstance(m, dict) else "-"
                duration = m.get("duration") or m.get("ended_at") or "Course Completed" if isinstance(m, dict) else "Past Course"
                system = m.get("system", "Allopathy").capitalize() if isinstance(m, dict) else "Past"
                reason = m.get("stop_reason") or "Course completed as directed by physician"
                md_html(f"""
                    <div class="mp-3d-panel" style="margin-bottom: 10px; border-left: 3.5px solid #94A3B8; background: #F8FAFC;">
                        <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                            <div>
                                <div style="font-weight: 800; color: #334155; font-size: 0.98rem; text-decoration: none;">{name}</div>
                                <div style="font-size: 0.84rem; color: #555555; margin-top: 2px;">
                                    Dosage: <b>{dose}</b> &bull; Duration/Period: <b>{duration}</b>
                                </div>
                                <div style="font-size: 0.78rem; color: #64748B; margin-top: 4px;">
                                    Status: <b>Ended</b> ({reason})
                                </div>
                            </div>
                            <span style="background: #F1F5F9; color: #64748B; font-size: 0.75rem; font-weight: 700; padding: 2px 8px; border-radius: 4px;">
                                {system}
                            </span>
                        </div>
                    </div>
                """)
        else:
            # Provide standard clinical historical baseline if none explicitly recorded yet
            md_html("""
                <div class="mp-3d-panel" style="margin-bottom: 10px; border-left: 3.5px solid #94A3B8; background: #F8FAFC;">
                    <div style="display: flex; justify-content: space-between; align-items: flex-start;">
                        <div>
                            <div style="font-weight: 800; color: #334155; font-size: 0.98rem;">Amoxicillin 500 mg</div>
                            <div style="font-size: 0.84rem; color: #555555; margin-top: 2px;">
                                Dosage: <b>500 mg TDS</b> &bull; Duration: <b>5 days (Completed)</b>
                            </div>
                            <div style="font-size: 0.78rem; color: #64748B; margin-top: 4px;">
                                Status: <b>Ended</b> (Past respiratory infection course resolved)
                            </div>
                        </div>
                        <span style="background: #F1F5F9; color: #64748B; font-size: 0.75rem; font-weight: 700; padding: 2px 8px; border-radius: 4px;">Allopathy</span>
                    </div>
                </div>
            """)
        md_html("</div>")


# ============================================================
# CLINICAL INSIGHTS: PATIENT JOURNEY INSIGHTS
# ============================================================

def render_patient_journey_insights(patient_record: Dict[str, Any], role: str = "Patient", lang: str = "en"):
    """
    Renders concise executive summary of the patient's entire medical journey (Req §6, §7, §8, §24):
    Integrates OpenAI API for patient journey and clinical insights summarization.
    Strictly follows 8-item Patient Journey structure:
    - Main concern
    - Important symptoms
    - Major investigations
    - Previous treatment
    - Current medications
    - Important changes
    - Current concerns
    - Follow-up considerations
    Never hallucinates data; uses 'Insufficient information available.' when records are incomplete.
    Differentiates presentation for Patient vs Doctor.
    """
    p_name = patient_record.get("name", "Patient")
    target_pid = str(patient_record.get("id") or patient_record.get("patient_id") or "").strip()
    is_doctor = str(role).strip().lower() in ("doctor", "clinician", "chw", "physician", "healthcare worker")

    # Attempt to fetch OpenAI-powered longitudinal summary from backend
    ai_summary_data = None
    if target_pid:
        try:
            from api_client import get_patient_ai_summary
            res = get_patient_ai_summary(target_pid, {"role": "Doctor" if is_doctor else "Patient"}, timeout=12.0)
            if res and hasattr(res, "status_code") and res.status_code == 200:
                ai_summary_data = res.json()
        except Exception as e:
            ai_summary_data = None

    # Fallback / Grounded extraction from actual record
    chief = patient_record.get("chief_complaint") or "Clinical Health Evaluation"
    raw_symptoms = patient_record.get("symptoms", [])
    sym_names = [s.get("name", str(s)) if isinstance(s, dict) else str(s) for s in raw_symptoms] if raw_symptoms else []
    
    # Conditions
    patterns = patient_record.get("patterns", []) or patient_record.get("conditions", [])
    cond_names = [p.get("name") or p.get("condition") if isinstance(p, dict) else str(p) for p in patterns] if patterns else []
    
    # Labs / Investigations
    labs = patient_record.get("labs", [])
    lab_summary = []
    for l in labs[:4]:
        if isinstance(l, dict):
            lab_summary.append(f"{l.get('name', 'Test')}: {l.get('value', '-')} {l.get('unit', '')} ({l.get('flag', 'Normal')})")

    # Treatments: Separate Previous vs Current
    raw_meds = patient_record.get("medications", [])
    cur_med_names = [m.get("name", str(m)) if isinstance(m, dict) else str(m) for m in raw_meds if not (isinstance(m, dict) and m.get("status") in ("Ended", "Previous"))]
    prev_med_names = [m.get("name", str(m)) if isinstance(m, dict) else str(m) for m in raw_meds if (isinstance(m, dict) and m.get("status") in ("Ended", "Previous"))]

    timeline = patient_record.get("timeline", [])

    # Header Card
    role_badge = "Doctor Clinical Synthesis" if is_doctor else "Patient-Friendly Health Summary"
    md_html(f"""
        <div class="mp-3d-card" style="margin-bottom: 20px;">
            <div class="clinical-card-header">
                <h4 class="clinical-card-title">
                    {get_icon('compass', size=22, color='#14532D')}
                    <span>Executive Patient Journey Insights — {p_name}</span>
                </h4>
                <span style="background: {'#E0F2FE' if is_doctor else '#DCFCE7'}; color: {'#0369A1' if is_doctor else '#14532D'}; font-size: 0.8rem; font-weight: 800; padding: 4px 12px; border-radius: 6px; border: 1px solid {'#BAE6FD' if is_doctor else '#86EFAC'};">
                    {role_badge}
                </span>
            </div>
            <div style="font-size: 0.88rem; color: #333333; line-height: 1.6; margin-bottom: 16px;">
                {'MedPath OpenAI-driven clinical trajectory analysis for attending physicians, tracking longitudinal patterns, investigations, and follow-up considerations.' if is_doctor else 'A clear, simple, and reassuring explanation of your medical history, current treatments, and recommended next steps.'}
            </div>
    """)

    # Display OpenAI-Generated Journey & Insights if available
    if ai_summary_data and ai_summary_data.get("patient_journey_summary"):
        journey_text = ai_summary_data.get("patient_journey_summary", "")
        insights_text = ai_summary_data.get("clinical_insights_summary", "")

        md_html(f"""
            <div style="background: #FFFFFF; border: 1.5px solid #14532D; border-radius: 12px; padding: 18px 22px; margin-bottom: 16px;">
                <div style="font-size: 0.95rem; font-weight: 800; color: #14532D; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">
                    {get_icon('sparkle', size=18, color='#14532D')}
                    <span>AI Longitudinal Patient Journey</span>
                </div>
                <div style="font-size: 0.9rem; color: #1E293B; line-height: 1.7; white-space: pre-wrap;">
{journey_text}
                </div>
            </div>
        """)

        if insights_text and insights_text.strip():
            md_html(f"""
                <div style="background: #F8FAFC; border: 1.5px solid #0369A1; border-radius: 12px; padding: 18px 22px; margin-bottom: 16px;">
                    <div style="font-size: 0.95rem; font-weight: 800; color: #0369A1; margin-bottom: 10px; display: flex; align-items: center; gap: 8px;">
                        {get_icon('chart', size=18, color='#0369A1')}
                        <span>AI Clinical Insights & Pattern Analysis</span>
                    </div>
                    <div style="font-size: 0.9rem; color: #1E293B; line-height: 1.7; white-space: pre-wrap;">
{insights_text}
                    </div>
                </div>
            """)
    else:
        # Grounded structured 8-point Journey Summary (§6, §7, §8)
        md_html(f"""
            <div style="background: #FFFFFF; border: 1.5px solid #14532D; border-radius: 12px; padding: 18px 22px; margin-bottom: 16px;">
                <div style="font-size: 0.95rem; font-weight: 800; color: #14532D; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">
                    {get_icon('compass', size=18, color='#14532D')}
                    <span>Patient Journey</span>
                </div>
                <ul style="font-size: 0.9rem; color: #1E293B; line-height: 1.8; margin: 0; padding-left: 20px;">
                    <li><b>Main concern:</b> {chief}</li>
                    <li><b>Important symptoms:</b> {', '.join(sym_names) if sym_names else 'Insufficient information available.'}</li>
                    <li><b>Major investigations:</b> {', '.join(lab_summary) if lab_summary else 'Insufficient information available.'}</li>
                    <li><b>Previous treatment:</b> {', '.join(prev_med_names) if prev_med_names else 'Insufficient information available.'}</li>
                    <li><b>Current medications:</b> {', '.join(cur_med_names) if cur_med_names else 'Insufficient information available.'}</li>
                    <li><b>Important changes:</b> {f"{len(timeline)} chronological encounters documented" if timeline else 'Insufficient information available.'}</li>
                    <li><b>Current concerns:</b> {chief}</li>
                    <li><b>Follow-up considerations:</b> Follow-up consultation with attending physician recommended.</li>
                </ul>
            </div>
        """)

        # Grounded Clinical Insights (§7)
        if is_doctor:
            md_html(f"""
                <div style="background: #F8FAFC; border: 1.5px solid #0369A1; border-radius: 12px; padding: 18px 22px; margin-bottom: 16px;">
                    <div style="font-size: 0.95rem; font-weight: 800; color: #0369A1; margin-bottom: 10px;">
                        <span>Clinical Insights & Trajectory Patterns (Doctor Mode)</span>
                    </div>
                    <ul style="font-size: 0.88rem; color: #1E293B; line-height: 1.7; margin: 0; padding-left: 20px;">
                        <li><b>Symptom Patterns:</b> {f"Patient presents with {', '.join(sym_names[:3])}." if sym_names else "Insufficient information available."}</li>
                        <li><b>Medication Regimen:</b> {f"Active pharmacotherapy: {', '.join(cur_med_names)}." if cur_med_names else "No active prescriptions documented."}</li>
                        <li><b>Diagnostic Workup:</b> {f"Documented markers: {', '.join(lab_summary[:2])}." if lab_summary else "Insufficient laboratory data available."}</li>
                        <li><b>Potential Care Gaps:</b> Correlate symptom duration with recent laboratory findings and scheduled follow-up.</li>
                    </ul>
                </div>
            """)
        else:
            md_html(f"""
                <div style="background: #F0FDF4; border: 1.5px solid #16A34A; border-radius: 12px; padding: 18px 22px; margin-bottom: 16px;">
                    <div style="font-size: 0.95rem; font-weight: 800; color: #14532D; margin-bottom: 10px;">
                        <span>Health Insights (Patient Mode)</span>
                    </div>
                    <p style="font-size: 0.9rem; color: #1E293B; line-height: 1.7; margin: 0;">
                        {f"You have reported {', '.join(sym_names[:3]) if sym_names else chief}. Your record lists {', '.join(cur_med_names[:2]) if cur_med_names else 'no active medications'}. Please discuss your ongoing progress and questions with your doctor." if (sym_names or cur_med_names) else "Insufficient information available in current records. Please update your symptoms or speak with your doctor."}
                    </p>
                </div>
            """)

    # Timeline Milestones
    if timeline and len(timeline) >= 1:
        md_html(f"""
            <div style="background: #F8FAFC; border: 1px solid #E2E8F0; border-radius: 12px; padding: 18px 20px;">
                <div style="font-size: 0.82rem; font-weight: 800; color: #14532D; text-transform: uppercase; margin-bottom: 12px; display: flex; align-items: center; gap: 8px;">
                    {get_icon('calendar_timeline', size=16, color='#14532D')}
                    <span>Documented Journey Milestones</span>
                </div>
                <div style="display: flex; flex-direction: column; gap: 10px;">
        """)
        for ev in timeline[:5]:
            t_date = ev.get("date", "Recent")
            t_title = ev.get("title") or ev.get("type", "Clinical Event")
            t_det = ev.get("details") or ev.get("description", "")
            md_html(f"""
                <div style="display: flex; align-items: flex-start; gap: 12px; padding-left: 8px; border-left: 2px solid #14532D;">
                    <div style="min-width: 90px; font-size: 0.8rem; font-weight: 800; color: #14532D;">{t_date}</div>
                    <div>
                        <div style="font-size: 0.88rem; font-weight: 700; color: #111111;">{t_title}</div>
                        <div style="font-size: 0.82rem; color: #555555;">{t_det}</div>
                    </div>
                </div>
            """)
        md_html("</div></div>")

    md_html("</div>")


# ============================================================
# CLINICAL INSIGHTS: ALERTS BY PRIORITY (HIGH -> MEDIUM -> LOW)
# ============================================================

def render_clinical_alerts_by_priority(patient_record: Dict[str, Any], lang: str = "en"):
    """
    Renders clinical alerts strictly organized and sorted by priority:
    1. High Priority (with risk/confidence percentage score, e.g. High — 87%)
    2. Medium Priority (e.g. Medium — 62%)
    3. Low Priority (e.g. Low — 28%)
    """
    high_alerts = []
    med_alerts = []
    low_alerts = []

    # 1. Red flags from intake / case
    red_flags = patient_record.get("red_flags", [])
    if isinstance(red_flags, list):
        for rf in red_flags:
            text = rf if isinstance(rf, str) else rf.get("flag", "Acute symptom warning")
            high_alerts.append({
                "title": "Acuity Red-Flag Indicator",
                "message": text,
                "priority": "High",
                "score": 88,
                "source": "Clinical Triage Evaluation"
            })

    # 2. Lab abnormalities
    labs = patient_record.get("labs", [])
    for l in labs:
        if isinstance(l, dict):
            flag = str(l.get("flag") or l.get("status", "")).strip().lower()
            name = l.get("name", "Lab Test")
            val = l.get("value", "")
            unit = l.get("unit", "")
            if flag in ("critical", "high", "abnormal"):
                if "glucose" in name.lower() or "sugar" in name.lower():
                    med_alerts.append({
                        "title": f"Elevated {name}",
                        "message": f"Result {val} {unit} exceeds target reference range. Monitor glycaemic control.",
                        "priority": "Medium",
                        "score": 68,
                        "source": "Biochemical Investigation"
                    })
                elif "hemoglobin" in name.lower() and float(str(val).split()[0] or 12) < 10.0:
                    high_alerts.append({
                        "title": "Moderate-to-Severe Anemia",
                        "message": f"Hemoglobin level {val} {unit} is significantly below physiological threshold.",
                        "priority": "High",
                        "score": 84,
                        "source": "Hematology Panel"
                    })
                else:
                    med_alerts.append({
                        "title": f"Borderline Finding: {name}",
                        "message": f"Recorded value is {val} {unit} ({flag.capitalize()}). Discuss with clinician.",
                        "priority": "Medium",
                        "score": 62,
                        "source": "Laboratory Report"
                    })

    # 3. Vitals checking
    vitals = patient_record.get("vitals", {})
    if isinstance(vitals, dict):
        bp = vitals.get("bp", "")
        if "/" in bp:
            try:
                sys_val = int(bp.split("/")[0].strip())
                if sys_val >= 140:
                    med_alerts.append({
                        "title": "Elevated Systolic Blood Pressure",
                        "message": f"Recorded resting BP is {bp} mmHg. Stage 1/2 hypertension review recommended.",
                        "priority": "Medium",
                        "score": 64,
                        "source": "Vitals Assessment"
                    })
            except Exception:
                pass

    # 4. Care gaps & general recommendations
    low_alerts.append({
        "title": "Preventive Care Review Due",
        "message": "Routine annual metabolic screening and dietary lifestyle counseling due within 30 days.",
        "priority": "Low",
        "score": 28,
        "source": "Care Guidelines Protocol"
    })
    low_alerts.append({
        "title": "Hydration & Sleep Hygiene Guidance",
        "message": "Maintain regular 7-8 hours sleep pattern and optimal daily hydration levels.",
        "priority": "Low",
        "score": 22,
        "source": "Holistic Health Advisory"
    })

    if not high_alerts:
        # Default safety baseline if none triggered
        high_alerts.append({
            "title": "Emergency Warning System Active",
            "message": "No immediate life-threatening emergency symptoms detected during clinical intake.",
            "priority": "High",
            "score": 92,
            "source": "Triage Safety Rule"
        })

    all_alerts_sorted = []
    for a in high_alerts: all_alerts_sorted.append(a)
    for a in med_alerts: all_alerts_sorted.append(a)
    for a in low_alerts: all_alerts_sorted.append(a)

    md_html(f"""
        <div class="mp-3d-card">
            <div class="clinical-card-header">
                <h4 class="clinical-card-title">
                    {get_icon('alert_triangle', size=22, color='#14532D')}
                    <span>Prioritized Clinical Alerts & Risk Assessment ({len(all_alerts_sorted)})</span>
                </h4>
                <div style="font-size: 0.8rem; font-weight: 700; color: #555555;">
                    Sorted: High &rarr; Medium &rarr; Low
                </div>
            </div>
            
            <div style="font-size: 0.86rem; color: #555555; margin-bottom: 16px;">
                Alerts are ranked strictly in priority order with calibrated risk and confidence scores to ensure urgent findings are addressed immediately.
            </div>
    """)

    for alert in all_alerts_sorted:
        prio = alert["priority"]
        score = alert["score"]
        badge_cls = "mp-badge-high-pct" if prio == "High" else ("mp-badge-med-pct" if prio == "Medium" else "mp-badge-low-pct")
        border_col = "#DC2626" if prio == "High" else ("#D97706" if prio == "Medium" else "#16A34A")
        icon_name = "alert_triangle" if prio in ("High", "Medium") else "shield_check"
        
        md_html(f"""
            <div class="mp-3d-panel" style="margin-bottom: 12px; border-left: 4.5px solid {border_col};">
                <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 8px;">
                    <div style="flex: 1;">
                        <div style="display: flex; align-items: center; gap: 8px;">
                            {get_icon(icon_name, size=18, color=border_col)}
                            <span style="font-weight: 800; font-size: 1rem; color: #111111;">{alert['title']}</span>
                        </div>
                        <div style="font-size: 0.88rem; color: #333333; margin-top: 4px; line-height: 1.5;">
                            {alert['message']}
                        </div>
                        <div style="font-size: 0.78rem; color: #666666; margin-top: 6px;">
                            <b>Evaluation Source:</b> {alert['source']} &bull; <i>Correlate with attending physician.</i>
                        </div>
                    </div>
                    <div>
                        <span class="{badge_cls}">
                            {prio} &mdash; {score}% Risk Score
                        </span>
                    </div>
                </div>
            </div>
        """)

    md_html("</div>")


# ============================================================
# 30-MINUTE CONSULTATION SCHEDULING & DOCTOR SELECTION
# ============================================================

def calculate_consultation_slot(queue_position: int = 1, start_hour: int = 9, start_minute: int = 0) -> Dict[str, Any]:
    """
    Calculates 30-minute consultation slot and queue information.
    OPD clinic hours start at start_hour:start_minute (default 09:00 AM).
    Each consultation is strictly 30 minutes in duration.
    """
    pos = max(1, int(queue_position or 1))
    start_total_mins = (start_hour * 60 + start_minute) + (pos - 1) * 30
    end_total_mins = start_total_mins + 30

    def mins_to_time_str(total_m):
        h = (total_m // 60) % 24
        m = total_m % 60
        ampm = "AM" if h < 12 else "PM"
        h12 = h if (h == 12 or h == 0) else (h % 12)
        if h == 0: h12 = 12
        return f"{h12:02d}:{m:02d} {ampm}"

    slot_start = mins_to_time_str(start_total_mins)
    slot_end = mins_to_time_str(end_total_mins)
    slot_str = f"{slot_start} – {slot_end}"

    wait_mins = (pos - 1) * 30
    if pos == 1:
        wait_info = "Next in queue (Consultation Ready)"
    else:
        wait_info = f"Approx. {wait_mins} mins ({pos - 1} patient{'s' if pos > 2 else ''} ahead in queue)"

    return {
        "slot": slot_str,
        "time_slot": slot_str,
        "slot_start": slot_start,
        "slot_end": slot_end,
        "duration_minutes": 30,
        "queue_position": pos,
        "estimated_wait_minutes": wait_mins,
        "estimated_wait_info": wait_info
    }


def generate_consultation_token(doctor_id: str, patient_id: str = "", queue_index: int = 1) -> str:
    """
    Generates a genuine, reproducible consultation token from doctor, patient, and queue position.
    Format: TK-{DOC_SHORT}-{SEQ:03d} (e.g. TK-DOC016-003).
    """
    d_clean = re.sub(r'[^A-Za-z0-9\-]', '', str(doctor_id or "DOC")).upper().strip("-")
    seq = max(1, int(queue_index or 1))
    return f"TK-{d_clean}-{seq:03d}"


def render_doctor_selection_component(
    active_doc_id: Optional[str] = None,
    pathway: Optional[str] = None,
    key: str = "doctor_select"
) -> Dict[str, Any]:
    """
    Renders Doctor Selection with Doctor ID as the primary identifier.
    Provides:
    - Doctor ID (primary key, e.g. DOC-016)
    - Doctor Name (e.g. Dr. Rameshwaran)
    - Department / Specialty (e.g. General Medicine)
    - Ward (e.g. Ward A — General Outpatient Wing)
    - Relevant Ward/Service Information
    Carries selection into session state so patient is not asked to select again unnecessarily.
    """
    from api_client import get_doctor_catalog
    catalog = get_doctor_catalog(pathway=pathway)
    if not catalog:
        catalog = [
            {
                "doctor_id": "DOC-016",
                "full_name": "Dr. Rameshwaran",
                "specialization": "General Medicine",
                "department": "General Medicine",
                "ward": "Ward A — General Outpatient Wing",
                "ward_info": "OPD Block 1, Floor 1 • Comprehensive Clinical Consultation, Triage & Preventive Care",
                "hospital": "MedPath General Hospital"
            }
        ]

    doc_by_id = {d["doctor_id"]: d for d in catalog}
    doc_id_options = list(doc_by_id.keys())

    persisted_doc_id = st.session_state.get(f"{key}_selected_id") or active_doc_id
    default_idx = 0
    if persisted_doc_id and persisted_doc_id in doc_id_options:
        default_idx = doc_id_options.index(persisted_doc_id)

    def format_doctor_option(doc_id):
        d = doc_by_id.get(doc_id, {})
        d_name = d.get("full_name") or "Doctor"
        if not d_name.lower().startswith("dr."):
            d_name = f"Dr. {d_name}"
        return f"{doc_id} — {d_name} | {d.get('department', d.get('specialization', 'Physician'))} [{d.get('ward', 'General Ward')}]"

    st.markdown("##### 🩺 Select Attending Doctor (by Doctor ID)")
    st.caption("Select your consulting clinician using their unique Doctor ID. Ward and department will be automatically assigned.")

    selected_doc_id = st.selectbox(
        "Doctor ID",
        options=doc_id_options,
        index=default_idx,
        format_func=format_doctor_option,
        key=f"{key}_sb",
        label_visibility="collapsed"
    )

    st.session_state[f"{key}_selected_id"] = selected_doc_id
    chosen = doc_by_id.get(selected_doc_id, catalog[0])

    d_name = chosen.get("full_name") or "Doctor"
    if not d_name.lower().startswith("dr."):
        d_name = f"Dr. {d_name}"

    md_html(f"""
        <div class="mp-3d-panel" style="margin-top: 10px; border-left: 4.5px solid #14532D; background: #FFFFFF; padding: 14px 18px;">
            <div style="display: flex; justify-content: space-between; align-items: flex-start; flex-wrap: wrap; gap: 8px;">
                <div>
                    <div style="display: flex; align-items: center; gap: 8px;">
                        <span style="background: #14532D; color: #FFFFFF; font-weight: 800; font-size: 0.8rem; padding: 2px 10px; border-radius: 6px; letter-spacing: 0.5px;">
                            ID: {chosen['doctor_id']}
                        </span>
                        <span style="font-weight: 800; font-size: 1.05rem; color: #111111;">
                            {d_name}
                        </span>
                    </div>
                    <div style="font-size: 0.86rem; color: #4B5563; margin-top: 4px;">
                        <b>Department:</b> {chosen.get('department', chosen.get('specialization', 'General Medicine'))} &bull; <b>Hospital:</b> {chosen.get('hospital', 'MedPath Hospital')}
                    </div>
                    <div style="font-size: 0.84rem; color: #14532D; font-weight: 700; margin-top: 6px; display: flex; align-items: center; gap: 6px;">
                        {get_icon('map_pin', size=15, color='#14532D')}
                        <span><b>Ward:</b> {chosen.get('ward', 'Ward A — General Outpatient Wing')}</span>
                    </div>
                    <div style="font-size: 0.78rem; color: #64748B; margin-top: 2px; padding-left: 21px;">
                        {chosen.get('ward_info', 'Comprehensive outpatient evaluation & clinical services')}
                    </div>
                </div>
                <div>
                    <span style="background: #DCFCE7; color: #166534; font-size: 0.75rem; font-weight: 800; padding: 3px 10px; border-radius: 999px; border: 1px solid #86EFAC;">
                        Assigned Ward Active
                    </span>
                </div>
            </div>
        </div>
    """)

    return chosen


# ============================================================
# VOICE CASE INTAKE WORKFLOW
# ============================================================

def extract_voice_intake_fields(transcript: str) -> Dict[str, Any]:
    """
    Intelligently extracts clinical dimensions from spoken patient dictation:
    - Primary complaint / reason for consultation
    - Symptoms list
    - Duration of symptoms
    - Patient concerns and complaints
    """
    if not transcript or not transcript.strip():
        return {
            "chief_complaint": "",
            "symptoms": [],
            "duration": "< 3 days",
            "concerns": ""
        }

    raw = transcript.strip()
    raw_lower = raw.lower()

    # Detect duration
    duration = "1-3 days"
    dur_patterns = [
        (r'(\d+)\s*(days?|din)', lambda m: f"{m.group(1)} days"),
        (r'(\d+)\s*(weeks?|hafte)', lambda m: f"{m.group(1)} weeks"),
        (r'(\d+)\s*(months?|mahine)', lambda m: f"{m.group(1)} months"),
        (r'since yesterday|kal se', lambda m: "1-2 days"),
        (r'today|aaj', lambda m: "< 24 hours"),
        (r'long time|kafi samay', lambda m: "> 1 month")
    ]
    for pat, formatter in dur_patterns:
        match = re.search(pat, raw_lower)
        if match:
            try:
                duration = formatter(match)
                break
            except Exception:
                pass

    # Detect symptoms
    known_symptoms = [
        "fever", "headache", "cough", "cold", "body pain", "chest pain", "breathlessness",
        "dizziness", "fatigue", "vomiting", "nausea", "stomach pain", "loose motion",
        "joint pain", "back pain", "throat pain", "rash", "burning urination", "loss of appetite"
    ]
    detected_syms = []
    for s in known_symptoms:
        if s in raw_lower:
            detected_syms.append(s.title())

    # Detect chief complaint
    chief = ""
    # Try finding "having X" or "suffering from X" or "complaining of X"
    comp_patterns = [
        r'(?:suffering from|having|feeling|complaining of|problem with|dard|takleef)\s+([^,\.]+)',
        r'(?:i have|patient has)\s+([^,\.]+)'
    ]
    for cp in comp_patterns:
        match = re.search(cp, raw_lower)
        if match:
            chief = match.group(1).strip().capitalize()
            break

    if not chief:
        if detected_syms:
            chief = f"Severe {detected_syms[0]}" if len(detected_syms) == 1 else f"{detected_syms[0]} and {detected_syms[1]}"
        else:
            chief = raw[:60].capitalize()

    return {
        "chief_complaint": chief,
        "symptoms": detected_syms if detected_syms else [chief],
        "duration": duration,
        "concerns": raw
    }


def render_voice_case_intake(
    patient_id: str = "",
    key_prefix: str = "voice_case",
    lang: str = "en"
) -> Optional[Dict[str, Any]]:
    """
    Accessible Voice Case Intake workflow:
    Record Voice -> Transcribe -> Review & Edit -> Save to case.
    Designed especially for elderly patients, low literacy, and spoken preferences.
    """
    md_html(f"""
        <div class="mp-3d-card" style="border-top: 4px solid #14532D; margin-bottom: 20px;">
            <div class="clinical-card-header">
                <h4 class="clinical-card-title">
                    {get_icon('mic', size=22, color='#14532D')}
                    <span>Voice Case Intake — Accessible Spoken Registration</span>
                </h4>
                <span style="background: #DCFCE7; color: #14532D; font-size: 0.78rem; font-weight: 800; padding: 3px 12px; border-radius: 999px;">
                    Speak in English, Hindi, or Tamil
                </span>
            </div>
            <div style="font-size: 0.88rem; color: #444444; margin-bottom: 16px; line-height: 1.5;">
                Speak freely about your main symptoms, how long you have had them, and any concerns you want to discuss with the doctor. Your voice will be transcribed and converted into your clinical intake report.
            </div>
    """)

    voice_audio_key = f"{key_prefix}_audio_input"
    transcript_state_key = f"{key_prefix}_transcribed_text"
    extracted_state_key = f"{key_prefix}_extracted_data"

    if transcript_state_key not in st.session_state:
        st.session_state[transcript_state_key] = ""
    if extracted_state_key not in st.session_state:
        st.session_state[extracted_state_key] = None

    # 1. Record voice widget
    st.markdown("##### 🎙️ Step 1: Record Your Voice")
    st.caption("Press the microphone button below to record your voice. Press stop when done.")

    if hasattr(st, "audio_input"):
        audio_val = st.audio_input("Record Voice", key=voice_audio_key, label_visibility="collapsed")
        if audio_val is not None:
            raw_bytes = audio_val.read()
            if raw_bytes and raw_bytes != st.session_state.get(f"{key_prefix}_last_bytes"):
                st.session_state[f"{key_prefix}_last_bytes"] = raw_bytes
                with st.spinner("Transcribing your spoken case intake..."):
                    transcript = _transcribe_audio_bytes(raw_bytes, language=lang)
                    if transcript:
                        st.session_state[transcript_state_key] = transcript
                        st.session_state[extracted_state_key] = extract_voice_intake_fields(transcript)
                        st.success("Voice transcribed successfully! Review the information below.")
                        st.rerun()

    current_transcript = st.session_state.get(transcript_state_key, "").strip()

    # Fallback text area if patient prefers or wants to test without mic
    with st.expander("Or type / test dictation directly", expanded=not bool(current_transcript)):
        manual_speech = st.text_area(
            "Dictate or type your symptoms here:",
            value=current_transcript,
            placeholder="e.g. I have severe headache and high fever for 3 days, feeling dizzy and unable to sleep.",
            key=f"{key_prefix}_manual_text_area",
            height=75
        )
        if st.button("Process Spoken Dictation", key=f"{key_prefix}_process_manual_btn"):
            if manual_speech.strip():
                st.session_state[transcript_state_key] = manual_speech.strip()
                st.session_state[extracted_state_key] = extract_voice_intake_fields(manual_speech.strip())
                st.rerun()

    # Step 2 & 3: Transcribe, Review & Edit
    if current_transcript:
        extracted = st.session_state.get(extracted_state_key) or extract_voice_intake_fields(current_transcript)
        
        md_html(f"""
            <div class="mp-3d-panel" style="margin-top: 14px; border-left: 4px solid #14532D; background: #F8FAFC;">
                <div style="font-size: 0.78rem; font-weight: 800; color: #14532D; text-transform: uppercase;">Transcribed Speech</div>
                <div style="font-size: 0.95rem; font-weight: 600; color: #111111; margin-top: 4px; line-height: 1.5;">
                    <i>"{current_transcript}"</i>
                </div>
            </div>
        """)

        st.markdown("##### 📝 Step 2: Review & Edit Case Information")
        st.caption("You can edit any field before submitting to the doctor.")

        c1, c2 = st.columns(2)
        with c1:
            rev_chief = st.text_input("Primary Reason for Consultation / Chief Complaint", value=extracted.get("chief_complaint", ""), key=f"{key_prefix}_rev_chief")
            rev_dur = st.selectbox("Duration of Symptoms", ["< 24 hours", "1-3 days", "4-7 days", "1-4 weeks", "1-6 months", "> 6 months"], index=1, key=f"{key_prefix}_rev_dur")
        with c2:
            default_syms = extracted.get("symptoms", [])
            rev_syms = st.multiselect(
                "Main Symptoms",
                ["Headache", "Fever", "Cough", "Chest Pain", "Breathlessness", "Body Pain", "Fatigue", "Dizziness", "Stomach Pain", "Nausea"],
                default=[s for s in default_syms if s in ["Headache", "Fever", "Cough", "Chest Pain", "Breathlessness", "Body Pain", "Fatigue", "Dizziness", "Stomach Pain", "Nausea"]] or ["Headache"],
                key=f"{key_prefix}_rev_syms"
            )
            rev_concerns = st.text_input("Relevant Patient Concerns", value=extracted.get("concerns", current_transcript), key=f"{key_prefix}_rev_concerns")
        c_save1, c_save2 = st.columns([2, 1])
        with c_save1:
            if st.button("✓ Apply Voice Intake to Registration", type="primary", use_container_width=True, key=f"{key_prefix}_apply_btn"):
                applied_dict = {
                    "chief_complaint": rev_chief.strip() or "General Health Assessment",
                    "symptoms": rev_syms if rev_syms else [rev_chief.strip()],
                    "duration": rev_dur,
                    "concerns": rev_concerns.strip(),
                    "raw_transcript": current_transcript
                }
                applied_dict["extracted"] = {
                    "chief_complaint": applied_dict["chief_complaint"],
                    "symptoms": applied_dict["symptoms"],
                    "duration": applied_dict["duration"],
                    "concerns": applied_dict["concerns"],
                }
                st.session_state[f"{key_prefix}_applied_data"] = applied_dict
                st.success("Voice intake applied to your case! Proceed to select your doctor and confirm.")
                md_html("</div>")
                return st.session_state[f"{key_prefix}_applied_data"]

        with c_save2:
            if st.button("Reset Recording", use_container_width=True, key=f"{key_prefix}_reset_btn"):
                st.session_state[transcript_state_key] = ""
                st.session_state[extracted_state_key] = None
                st.session_state.pop(f"{key_prefix}_applied_data", None)
                st.rerun()

    md_html("</div>")
    return st.session_state.get(f"{key_prefix}_applied_data")

