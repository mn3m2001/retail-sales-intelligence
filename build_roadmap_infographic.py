"""Generate a 2560x1440 16:9 conference-grade roadmap infographic PNG and 1-slide PPTX."""

from __future__ import annotations

import subprocess
import os
import json
import shutil
import tempfile
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.util import Inches


BASE_DIR = Path(__file__).resolve().parent
HTML_TMP = BASE_DIR / "build" / "_roadmap_infographic_tmp.html"
PNG_OUT = BASE_DIR / "images" / "DEPI_Project_Roadmap_Infographic.png"
PPTX_OUT = BASE_DIR / "build" / "DEPI_Project_Roadmap_Slide.pptx"
CHROME_EXE = os.getenv("CHROME_EXE") or shutil.which("google-chrome") or shutil.which("chromium") or Path(r"C:\Program Files\Google\Chrome\Application\chrome.exe")


def build_html() -> str:
    metrics = json.loads((BASE_DIR / "artifacts/model_metrics.json").read_text())
    return """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>DEPI Project Roadmap Infographic</title>
<style>
  * { box-sizing: border-box; margin: 0; padding: 0; }
  html, body {
    width: 2560px;
    height: 1440px;
    overflow: hidden;
    font-family: "Segoe UI", -apple-system, BlinkMacSystemFont, Roboto, Arial, sans-serif;
    background: linear-gradient(135deg, #F8FAFC 0%, #EFF6FF 52%, #F5F3FF 100%);
    color: #0F172A;
  }
  .canvas {
    width: 2560px;
    height: 1440px;
    padding: 36px 52px 32px 52px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 22px;
  }

  /* HEADER (~8% height = ~116px) */
  .header {
    height: 116px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    background: rgba(255, 255, 255, 0.88);
    border: 1px solid rgba(30, 58, 138, 0.12);
    border-radius: 20px;
    padding: 0 32px;
    box-shadow: 0 10px 30px rgba(15, 23, 42, 0.06);
  }
  .brand-block {
    display: flex;
    align-items: center;
    gap: 20px;
    min-width: 470px;
  }
  .depi-badge {
    width: 72px;
    height: 72px;
    border-radius: 16px;
    background: linear-gradient(135deg, #1E3A8A 0%, #2563EB 60%, #0891B2 100%);
    color: #FFFFFF;
    display: flex;
    align-items: center;
    justify-content: center;
    font-size: 24px;
    font-weight: 800;
    letter-spacing: 0.04em;
    box-shadow: 0 8px 18px rgba(37, 99, 235, 0.25);
  }
  .brand-text .org {
    font-size: 16px;
    font-weight: 700;
    color: #1E3A8A;
    letter-spacing: 0.02em;
  }
  .brand-text .track {
    font-size: 20px;
    font-weight: 700;
    color: #0F172A;
    margin-top: 2px;
  }
  .brand-text .track span {
    color: #6D28D9;
  }

  .title-center {
    flex: 1;
    padding: 0 28px;
    border-left: 2px solid #E2E8F0;
    border-right: 2px solid #E2E8F0;
  }
  .title-center h1 {
    font-size: 34px;
    font-weight: 800;
    color: #0F172A;
    letter-spacing: -0.01em;
    line-height: 1.15;
  }
  .title-center p {
    font-size: 17px;
    color: #475569;
    margin-top: 6px;
    font-weight: 500;
  }

  .hero-kpis {
    display: flex;
    gap: 14px;
    padding-left: 24px;
  }
  .hkpi {
    background: #F8FAFC;
    border: 1px solid #E2E8F0;
    border-radius: 14px;
    padding: 10px 18px;
    text-align: center;
    min-width: 138px;
  }
  .hkpi .v {
    font-size: 24px;
    font-weight: 800;
    color: #1E3A8A;
    font-variant-numeric: tabular-nums;
  }
  .hkpi.green .v { color: #15803D; }
  .hkpi.purple .v { color: #6D28D9; }
  .hkpi.cyan .v { color: #0891B2; }
  .hkpi .l {
    font-size: 13px;
    font-weight: 600;
    color: #64748B;
    margin-top: 2px;
  }

  /* ROW 1: LEFT-TO-RIGHT 4-BLOCK ROADMAP */
  .roadmap-row {
    display: flex;
    align-items: stretch;
    gap: 14px;
    height: 365px;
  }
  .rm-card {
    flex: 1;
    background: rgba(255, 255, 255, 0.90);
    border: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 22px;
    padding: 26px 28px;
    box-shadow: 0 12px 32px rgba(15, 23, 42, 0.06);
    display: flex;
    flex-direction: column;
    position: relative;
    overflow: hidden;
  }
  .rm-card::before {
    content: "";
    position: absolute;
    top: 0; left: 0; right: 0;
    height: 6px;
  }
  .rm-orange::before { background: linear-gradient(90deg, #EA580C, #FB923C); }
  .rm-blue::before   { background: linear-gradient(90deg, #1E3A8A, #2563EB); }
  .rm-cyan::before   { background: linear-gradient(90deg, #0891B2, #06B6D4); }
  .rm-green::before  { background: linear-gradient(90deg, #15803D, #22C55E); }

  .card-head {
    display: flex;
    align-items: center;
    gap: 14px;
    margin-bottom: 18px;
  }
  .icon-box {
    width: 52px;
    height: 52px;
    border-radius: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }
  .ic-orange { background: #FFF7ED; color: #EA580C; }
  .ic-blue   { background: #EFF6FF; color: #1E3A8A; }
  .ic-cyan   { background: #ECFEFF; color: #0891B2; }
  .ic-green  { background: #F0FDF4; color: #15803D; }
  .ic-purple { background: #F5F3FF; color: #6D28D9; }

  .card-head .step-num {
    font-size: 13px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.06em;
    color: #64748B;
  }
  .card-head h2 {
    font-size: 24px;
    font-weight: 700;
    color: #0F172A;
    margin-top: 2px;
  }

  .kw-list {
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 13px;
    margin-top: 4px;
  }
  .kw-list li {
    display: flex;
    align-items: flex-start;
    gap: 12px;
    font-size: 18.5px;
    line-height: 1.38;
    color: #334155;
    font-weight: 500;
  }
  .kw-list li strong { color: #0F172A; font-weight: 700; }
  .dot {
    width: 10px;
    height: 10px;
    border-radius: 50%;
    margin-top: 8px;
    flex-shrink: 0;
  }
  .d-orange { background: #EA580C; }
  .d-blue   { background: #2563EB; }
  .d-cyan   { background: #0891B2; }
  .d-green  { background: #15803D; }
  .d-purple { background: #6D28D9; }

  .flow-arrow {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 34px;
    flex-shrink: 0;
    color: #94A3B8;
  }

  /* ROW 2: 3 ENGINEERING PANELS */
  .middle-row {
    display: grid;
    grid-template-columns: 1.25fr 1fr 1.05fr;
    gap: 22px;
    height: 585px;
  }
  .panel {
    background: rgba(255, 255, 255, 0.92);
    border: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 22px;
    padding: 26px 28px;
    box-shadow: 0 12px 32px rgba(15, 23, 42, 0.06);
    display: flex;
    flex-direction: column;
  }

  /* System Architecture Flow */
  .arch-grid {
    display: grid;
    grid-template-columns: 1fr auto 1fr;
    row-gap: 18px;
    column-gap: 14px;
    align-items: center;
    margin-top: 8px;
    flex: 1;
  }
  .arch-node {
    background: #F8FAFC;
    border: 1.5px solid #CBD5E1;
    border-radius: 14px;
    padding: 15px 18px;
    display: flex;
    align-items: center;
    gap: 14px;
  }
  .arch-node.highlight {
    background: linear-gradient(135deg, #EFF6FF, #ECFEFF);
    border-color: #2563EB;
  }
  .arch-node.ai-node {
    background: linear-gradient(135deg, #F5F3FF, #EFF6FF);
    border-color: #6D28D9;
  }
  .arch-node .a-title {
    font-size: 18px;
    font-weight: 700;
    color: #0F172A;
  }
  .arch-node .a-sub {
    font-size: 14.5px;
    color: #475569;
    margin-top: 2px;
  }
  .arch-conn {
    color: #2563EB;
    font-size: 24px;
    font-weight: 800;
    text-align: center;
  }

  /* AI Components */
  .ai-grid {
    display: flex;
    flex-direction: column;
    gap: 14px;
    flex: 1;
    justify-content: space-between;
  }
  .ai-card {
    background: #FAF5FF;
    border: 1px solid rgba(109, 40, 217, 0.18);
    border-left: 5px solid #6D28D9;
    border-radius: 14px;
    padding: 15px 18px;
  }
  .ai-card h3 {
    font-size: 18px;
    font-weight: 700;
    color: #4C1D95;
    margin-bottom: 5px;
  }
  .ai-card p {
    font-size: 16px;
    color: #334155;
    line-height: 1.38;
    font-weight: 500;
  }

  /* Tech Stack & Future */
  .badge-wrap {
    display: flex;
    flex-wrap: wrap;
    gap: 10px;
    margin-top: 4px;
    margin-bottom: 22px;
  }
  .tech-badge {
    background: #F1F5F9;
    border: 1px solid #CBD5E1;
    color: #0F172A;
    padding: 9px 16px;
    border-radius: 10px;
    font-size: 16px;
    font-weight: 700;
  }
  .tech-badge.primary { background: #EFF6FF; border-color: #93C5FD; color: #1E3A8A; }
  .tech-badge.purple  { background: #F5F3FF; border-color: #C4B5FD; color: #5B21B6; }
  .tech-badge.cyan    { background: #ECFEFF; border-color: #67E8F9; color: #0E7490; }

  .future-box {
    background: #FFF7ED;
    border: 1px solid rgba(234, 88, 12, 0.22);
    border-left: 5px solid #EA580C;
    border-radius: 14px;
    padding: 16px 20px;
    margin-top: auto;
  }
  .future-box h3 {
    font-size: 18px;
    font-weight: 700;
    color: #9A3412;
    margin-bottom: 10px;
  }
  .future-box ul {
    list-style: none;
    display: flex;
    flex-direction: column;
    gap: 8px;
    font-size: 16px;
    color: #334155;
    font-weight: 500;
  }

  /* BOTTOM STRIP: TIMELINE + OUTCOMES */
  .bottom-row {
    display: grid;
    grid-template-columns: 1.15fr 1fr;
    gap: 22px;
    height: 225px;
  }
  .bottom-panel {
    background: rgba(255, 255, 255, 0.92);
    border: 1px solid rgba(15, 23, 42, 0.08);
    border-radius: 20px;
    padding: 20px 28px;
    box-shadow: 0 10px 26px rgba(15, 23, 42, 0.05);
    display: flex;
    flex-direction: column;
    justify-content: space-between;
  }
  .bp-title {
    font-size: 19px;
    font-weight: 700;
    color: #0F172A;
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .timeline {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 8px;
    margin-top: 8px;
  }
  .tl-step {
    flex: 1;
    background: #F8FAFC;
    border: 1.5px solid #CBD5E1;
    border-radius: 12px;
    padding: 14px 10px;
    text-align: center;
  }
  .tl-step .t-num {
    font-size: 12px;
    font-weight: 800;
    color: #2563EB;
    margin-bottom: 4px;
  }
  .tl-step .t-lbl {
    font-size: 15.5px;
    font-weight: 700;
    color: #0F172A;
  }
  .tl-arrow {
    color: #2563EB;
    font-size: 20px;
    font-weight: 800;
  }

  .outcomes-grid {
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 12px;
    margin-top: 8px;
  }
  .outcome-pill {
    background: #F0FDF4;
    border: 1px solid rgba(21, 128, 61, 0.25);
    color: #14532D;
    border-radius: 12px;
    padding: 13px 16px;
    font-size: 16.5px;
    font-weight: 700;
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .chk {
    color: #15803D;
    font-size: 18px;
    font-weight: 800;
  }
  .ai-card { position: relative; }
  .ai-card:not(:last-child)::after { content: "↓"; position:absolute; left:48%; top:100%; color:#6D28D9; font-size:32px; }
  .ai-card p, .ai-card h3 {font-size:20px}
  .kw-list li {font-size:20px}
  .a-sub, .tech-badge, .future-box li {font-size:18px}
</style>
</head>
<body>
<div class="canvas">

  <!-- HEADER (~8% HEIGHT) -->
  <header class="header">
    <div class="brand-block">
      <div class="depi-badge">DEPI</div>
      <div class="brand-text">
        <div class="org">Digital Egypt Pioneers Initiative</div>
        <div class="track">Track: <span>AI &amp; Data Science</span></div>
      </div>
    </div>
    <div class="title-center">
      <h1>Retail Demand &amp; Sales Intelligence Platform</h1>
      <p>Which products drive revenue, and how many units will each store sell next week?</p>
    </div>
    <div class="hero-kpis">
      <div class="hkpi"><div class="v">$22.66M</div><div class="l">Total Revenue</div></div>
      <div class="hkpi cyan"><div class="v">290,850</div><div class="l">Weekly Rows</div></div>
      <div class="hkpi green"><div class="v">MAE 12.14</div><div class="l">−11.3% vs last week</div></div>
      <div class="hkpi purple"><div class="v">R² 0.907</div><div class="l">__WEEKS__-week test</div></div>
    </div>
  </header>

  <!-- ROW 1: LEFT-TO-RIGHT ROADMAP -->
  <section class="roadmap-row">
    <div class="rm-card rm-orange">
      <div class="card-head">
        <div class="icon-box ic-orange">
          <svg width="28" height="28" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><circle cx="12" cy="12" r="10"/><path d="M12 8v4l3 3"/></svg>
        </div>
        <div><div class="step-num">01 · Problem</div><h2>Business Problem</h2></div>
      </div>
      <ul class="kw-list">
        <li><span class="dot d-orange"></span><span><strong>Revenue:</strong> Which items and stores lead?</span></li>
        <li><span class="dot d-orange"></span><span><strong>Ordering:</strong> Last week alone misses changes</span></li>
        <li><span class="dot d-orange"></span><span><strong>Store managers:</strong> Need item-level forecasts</span></li>
      </ul>
    </div>

    <div class="flow-arrow">
      <svg width="28" height="28" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
    </div>

    <div class="rm-card rm-blue">
      <div class="card-head">
        <div class="icon-box ic-blue">
          <svg width="28" height="28" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><ellipse cx="12" cy="5" rx="9" ry="3"/><path d="M3 5v14c0 1.66 4 3 9 3s9-1.34 9-3V5"/><path d="M3 12c0 1.66 4 3 9 3s9-1.34 9-3"/></svg>
        </div>
        <div><div class="step-num">02 · Foundation</div><h2>Data &amp; SQLite Pipeline</h2></div>
      </div>
      <ul class="kw-list">
        <li><span class="dot d-blue"></span><span><strong>Walmart M5 Scope:</strong> 105 top items, 10 stores, 3 states, 277 full weeks</span></li>
        <li><span class="dot d-blue"></span><span><strong>Data Integrity:</strong> Missing prices kept null</span></li>
        <li><span class="dot d-blue"></span><span><strong>4-Table Schema:</strong> <code>stores</code>, <code>items</code>, <code>weeks</code>, <code>sales</code> linked via FKs</span></li>
      </ul>
    </div>

    <div class="flow-arrow">
      <svg width="28" height="28" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
    </div>

    <div class="rm-card rm-cyan">
      <div class="card-head">
        <div class="icon-box ic-cyan">
          <svg width="28" height="28" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><rect x="3" y="3" width="18" height="18" rx="2"/><path d="M3 9h18M9 21V9"/></svg>
        </div>
        <div><div class="step-num">03 · Solution</div><h2>Core App Features</h2></div>
      </div>
      <ul class="kw-list">
        <li><span class="dot d-cyan"></span><span><strong>Executive Dashboard:</strong> 5 KPIs, 6 Plotly charts &amp; live filters</span></li>
        <li><span class="dot d-cyan"></span><span><strong>Next-Week Forecast:</strong> 16 weeks of history, one week ahead</span></li>
        <li><span class="dot d-cyan"></span><span><strong>Price Simulator:</strong> Price changes from −30% to +20%</span></li>
        <li><span class="dot d-cyan"></span><span><strong>Model Benchmark:</strong> 3 rules, 3 models, __WEEKS__ test weeks</span></li>
      </ul>
    </div>

    <div class="flow-arrow">
      <svg width="28" height="28" fill="none" stroke="currentColor" stroke-width="2.5" viewBox="0 0 24 24"><path d="M5 12h14M13 6l6 6-6 6"/></svg>
    </div>

    <div class="rm-card rm-green">
      <div class="card-head">
        <div class="icon-box ic-green">
          <svg width="28" height="28" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M18 10h-1.26A8 8 0 1 0 9 20h9a5 5 0 0 0 0-10z"/></svg>
        </div>
        <div><div class="step-num">04 · Delivery</div><h2>Cloud Deployment</h2></div>
      </div>
      <ul class="kw-list">
        <li><span class="dot d-green"></span><span><strong>GitHub Team Repo:</strong> Code, data and model</span></li>
        <li><span class="dot d-green"></span><span><strong>Streamlit Cloud:</strong> Interactive web application</span></li>
        <li><span class="dot d-green"></span><span><strong>Performance:</strong> Cached data and model</span></li>
      </ul>
    </div>
  </section>

  <!-- ROW 2: ARCHITECTURE + AI + STACK/FUTURE -->
  <section class="middle-row">
    <!-- Architecture -->
    <div class="panel">
      <div class="card-head">
        <div class="icon-box ic-blue">
          <svg width="28" height="28" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><rect x="2" y="2" width="20" height="8" rx="2"/><rect x="2" y="14" width="20" height="8" rx="2"/><path d="M6 6h.01M6 18h.01"/></svg>
        </div>
        <div><div class="step-num">Actual System Flow</div><h2>System Architecture</h2></div>
      </div>
      <div class="arch-grid">
        <div class="arch-node">
          <div><div class="a-title">1. Raw CSV Sources</div><div class="a-sub">Sales, Sell Prices &amp; Calendar</div></div>
        </div>
        <div class="arch-conn">&rarr;</div>
        <div class="arch-node">
          <div><div class="a-title">2. SQLite (sales.db)</div><div class="a-sub">4-Table Relational DB + CASE SQL</div></div>
        </div>

        <div class="arch-node ai-node">
          <div><div class="a-title">3. Lag Feature Engine</div><div class="a-sub">Lags 1–3 and 52, four-week mean</div></div>
        </div>
        <div class="arch-conn">&rarr;</div>
        <div class="arch-node ai-node">
          <div><div class="a-title">4. HistGradientBoosting</div><div class="a-sub">Saved model (joblib)</div></div>
        </div>

        <div class="arch-node highlight">
          <div><div class="a-title">5. Streamlit App + Cache</div><div class="a-sub">@st.cache_data &amp; @st.cache_resource</div></div>
        </div>
        <div class="arch-conn">&rarr;</div>
        <div class="arch-node highlight">
          <div><div class="a-title">6. Live Cloud Web UI</div><div class="a-sub">Interactive Plotly Dashboards &amp; Forecasts</div></div>
        </div>
      </div>
    </div>

    <!-- AI Components -->
    <div class="panel">
      <div class="card-head">
        <div class="icon-box ic-purple">
          <svg width="28" height="28" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><path d="M12 2a4 4 0 0 1 4 4v1a3 3 0 0 1 3 3v2a3 3 0 0 1-3 3h-1v4a2 2 0 0 1-2 2h-2a2 2 0 0 1-2-2v-4H8a3 3 0 0 1-3-3v-2a3 3 0 0 1 3-3V6a4 4 0 0 1 4-4z"/></svg>
        </div>
        <div><div class="step-num">Machine Learning</div><h2>AI &amp; Forecasting Modules</h2></div>
      </div>
      <div class="ai-grid">
        <div class="ai-card">
          <h3>1. Build weekly inputs</h3>
          <p>Sales history, planned price, calendar and SNAP days</p>
        </div>
        <div class="ai-card">
          <h3>2. Compare forecast errors</h3>
          <p>57,709 test rows across __WEEKS__ weeks</p>
        </div>
        <div class="ai-card">
          <h3>3. Gradient Boosting vs last week</h3>
          <p>MAE 12.14 (−11.3%) · RMSE 23.21 (−12.2%) · R² 0.907</p>
        </div>
      </div>
    </div>

    <!-- Tech Stack & Future -->
    <div class="panel">
      <div class="card-head">
        <div class="icon-box ic-cyan">
          <svg width="28" height="28" fill="none" stroke="currentColor" stroke-width="2" viewBox="0 0 24 24"><polyline points="16 18 22 12 16 6"/><polyline points="8 6 2 12 8 18"/></svg>
        </div>
        <div><div class="step-num">Verified Stack</div><h2>Technology Stack &amp; Roadmap</h2></div>
      </div>
      <div class="badge-wrap">
        <span class="tech-badge primary">Python</span>
        <span class="tech-badge primary">SQLite</span>
        <span class="tech-badge">Pandas</span>
        <span class="tech-badge">NumPy</span>
        <span class="tech-badge purple">scikit-learn</span>
        <span class="tech-badge purple">Joblib</span>
        <span class="tech-badge cyan">Streamlit</span>
        <span class="tech-badge cyan">Plotly</span>
        <span class="tech-badge">Matplotlib</span>
        <span class="tech-badge">Jupyter</span>
        <span class="tech-badge">GitHub</span>
      </div>
      <div class="future-box">
        <h3>Future Enhancements</h3>
        <ul>
          <li>&bull; Expand scope to slow-moving long-tail SKUs</li>
          <li>&bull; Add rolling time-series cross-validation &amp; tuning</li>
          <li>&bull; Connect automated weekly store restock alerts</li>
        </ul>
      </div>
    </div>
  </section>

  <!-- BOTTOM ROW: TIMELINE + OUTCOMES -->
  <section class="bottom-row">
    <div class="bottom-panel">
      <div class="bp-title">
        <svg width="22" height="22" fill="none" stroke="#2563EB" stroke-width="2.2" viewBox="0 0 24 24"><path d="M3 12h18M3 6h18M3 18h18"/></svg>
        Development Timeline
      </div>
      <div class="timeline">
        <div class="tl-step"><div class="t-num">PHASE 1</div><div class="t-lbl">Data Cleaning</div></div>
        <div class="tl-arrow">&rarr;</div>
        <div class="tl-step"><div class="t-num">PHASE 2</div><div class="t-lbl">SQLite Schema</div></div>
        <div class="tl-arrow">&rarr;</div>
        <div class="tl-step"><div class="t-num">PHASE 3</div><div class="t-lbl">EDA &amp; KPIs</div></div>
        <div class="tl-arrow">&rarr;</div>
        <div class="tl-step"><div class="t-num">PHASE 4</div><div class="t-lbl">ML Benchmark</div></div>
        <div class="tl-arrow">&rarr;</div>
        <div class="tl-step"><div class="t-num">PHASE 5</div><div class="t-lbl">Streamlit App</div></div>
        <div class="tl-arrow">&rarr;</div>
        <div class="tl-step"><div class="t-num">PHASE 6</div><div class="t-lbl">Cloud Deploy</div></div>
      </div>
    </div>

    <div class="bottom-panel">
      <div class="bp-title">
        <svg width="22" height="22" fill="none" stroke="#15803D" stroke-width="2.2" viewBox="0 0 24 24"><path d="M22 11.08V12a10 10 0 1 1-5.93-9.14"/><polyline points="22 4 12 14.01 9 11.01"/></svg>
        Project Outcomes
      </div>
      <div class="outcomes-grid">
        <div class="outcome-pill"><span class="chk">&#10004;</span> Live Web Application</div>
        <div class="outcome-pill"><span class="chk">&#10004;</span> SQLite Database</div>
        <div class="outcome-pill"><span class="chk">&#10004;</span> Trained AI Model</div>
        <div class="outcome-pill"><span class="chk">&#10004;</span> Interactive Dashboard</div>
        <div class="outcome-pill"><span class="chk">&#10004;</span> GitHub Source Code</div>
        <div class="outcome-pill"><span class="chk">&#10004;</span> Slides &amp; Report</div>
      </div>
    </div>
  </section>

</div>
</body>
</html>
""".replace("__WEEKS__", str(metrics["metadata"]["test_weeks"]))


def main() -> None:
    PNG_OUT.parent.mkdir(parents=True, exist_ok=True)
    PPTX_OUT.parent.mkdir(exist_ok=True)
    HTML_TMP.write_text(build_html(), encoding="utf-8")
    cmd = [
        str(CHROME_EXE),
        "--headless=new",
        "--disable-gpu",
        "--window-size=2560,1440",
        "--force-device-scale-factor=1",
        "--hide-scrollbars",
        f"--screenshot={PNG_OUT}",
        HTML_TMP.resolve().as_uri(),
    ]
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
        cmd.insert(1, f"--user-data-dir={profile}")
        subprocess.run(cmd, check=True)
    if HTML_TMP.exists():
        HTML_TMP.unlink()

    with Image.open(PNG_OUT) as im:
        print(f"Saved PNG: {PNG_OUT} | size={im.size} | {PNG_OUT.stat().st_size / 1024:.1f} KB")

    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    slide.shapes.add_picture(str(PNG_OUT), Inches(0), Inches(0), width=prs.slide_width, height=prs.slide_height)
    prs.save(PPTX_OUT)
    print(f"Saved PPTX: {PPTX_OUT} ({PPTX_OUT.stat().st_size / 1024:.1f} KB)")


if __name__ == "__main__":
    main()
