import streamlit as st
import pandas as pd
import altair as alt
import math

# -----------------------------------------------------------------------------
# 1. 페이지 기본 설정 (블루 톤 테마 적용)
# -----------------------------------------------------------------------------
st.set_page_config(
    page_title="태양광 발전 수익 시뮬레이터",
    page_icon="☀️",
    layout="wide"
)

# 커스텀 CSS로 블루톤 강조 및 폰트 가독성 향상
st.markdown("""
    <style>
    .main .block-container {
        padding-top: 2rem;
        padding-bottom: 2rem;
    }
    h1, h2, h3 {
        color: #004E8C; /* 신뢰감 있는 블루 */
        font-family: "Malgun Gothic", sans-serif;
    }
    .stMetric {
        background-color: #F0F8FF; /* 연한 블루 배경 */
        padding: 15px;
        border-radius: 10px;
        border: 1px solid #D6EAF8;
    }
    .stSlider > div > div > div > div {
        color: #004E8C;
    }
    </style>
""", unsafe_allow_html=True)

# -----------------------------------------------------------------------------
# 2. 데이터 및 변수 설정
# -----------------------------------------------------------------------------

# 지역별 월평균 일조시간 데이터 (기상청 유사 데이터 매핑)
region_data = {
    "가평군": [2.6, 3.2, 3.8, 4.3, 4.6, 4.1, 3.5, 3.7, 3.6, 3.4, 2.8, 2.5],
    "고양시 덕양구": [2.7, 3.3, 3.9, 4.4, 4.7, 4.2, 3.6, 3.8, 3.7, 3.5, 2.9, 2.6],
    "과천시": [2.8, 3.4, 4.0, 4.5, 4.8, 4.3, 3.7, 3.9, 3.8, 3.6, 3.0, 2.7],
    "성남시 분당구": [2.8, 3.4, 3.9, 4.4, 4.5, 4.2, 3.6, 3.8, 3.7, 3.5, 2.9, 2.7],
    "수원시 권선구": [2.8, 3.4, 3.9, 4.4, 4.5, 4.2, 3.6, 3.8, 3.7, 3.5, 2.9, 2.7],
    "수원시 팔달구": [2.8, 3.4, 3.9, 4.4, 4.5, 4.2, 3.6, 3.8, 3.7, 3.5, 2.9, 2.7],
    "안성시 공도읍": [2.8, 3.4, 3.9, 4.4, 4.5, 4.2, 3.6, 3.8, 3.7, 3.5, 2.9, 2.7],
    "안양시 동안구": [2.7, 3.3, 3.8, 4.3, 4.6, 4.1, 3.5, 3.7, 3.6, 3.4, 2.8, 2.5],
    "용인시 수지구": [2.8, 3.4, 3.9, 4.4, 4.5, 4.2, 3.6, 3.8, 3.7, 3.5, 2.9, 2.7],
    "평택시 고덕면": [2.9, 3.5, 4.0, 4.5, 4.6, 4.3, 3.7, 3.9, 3.8, 3.6, 3.0, 2.8],
}

# -----------------------------------------------------------------------------
# 3. 사이드바 입력 UI
# -----------------------------------------------------------------------------
with st.sidebar:
    st.header("⚙️ 설정 및 입력")
    
    # 지역 선택 (가나다순 정렬)
    selected_region = st.selectbox(
        "설치 지역 선택", 
        sorted(region_data.keys())
    )
    
    st.subheader("설비 및 단가")
    capacity = st.number_input("설비 용량 (kW)", value=100.0, step=10.0)
    smp_price = st.number_input("SMP 단가 (원/kWh)", value=106.93, step=0.1)
    rec_price = st.number_input("REC 단가 (원/REC)", value=71499.0, step=100.0)
    weight = st.number_input("REC 가중치", value=1.5, step=0.1)
    cost_per_kw = st.number_input("kW당 설치비 (원)", value=1000000, step=100000)

# -----------------------------------------------------------------------------
# 4. 발전량 및 수익 계산 로직 (20년)
# -----------------------------------------------------------------------------
total_cost = capacity * cost_per_kw
months_in_20_years = 240
data_list = []

carryover_rec = 0.0 # 이월된 REC 소수점
cumulative_profit = 0.0
roi_year = None # 자부담 회수 기간

for m in range(1, months_in_20_years + 1):
    year_num = (m - 1) // 12 + 1
    month_idx = (m - 1) % 12  # 0: 1월, 1: 2월...
    
    # 효율 계산 (1년차:100%, 2년차:99%, 3년차부터 -0.5%)
    if year_num == 1:
        efficiency = 1.0
    elif year_num == 2:
        efficiency = 0.99
    else:
        efficiency = 0.99 - (year_num - 2) * 0.005
    
    # 윤년 계산 (2026년 시작 기준)
    curr_year = 2026 + (year_num - 1)
    # 각 월의 일수 (기본)
    days_in_month = [31, 28, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31]
    # 윤년 체크 (4로 나누어 떨어지는 해의 2월은 29일)
    if (curr_year % 4 == 0) and (month_idx == 1): # 2월(index 1)
        days = 29
    else:
        days = days_in_month[month_idx]
    
    # 일조시간
    daily_sunshine = region_data[selected_region][month_idx]
    
    # 월간 발전량 (kWh)
    monthly_gen = capacity * daily_sunshine * days * efficiency
    
    # SMP 수익
    smp_profit = monthly_gen * smp_price
    
    # REC 계산 (이월 로직 포함)
    current_rec_generated = monthly_gen / 1000.0
    total_available_rec = current_rec_generated + carryover_rec
    
    issued_rec = math.floor(total_available_rec) # 정수 발급
    carryover_rec = total_available_rec - issued_rec # 소수점 이월
    
    rec_profit = issued_rec * weight * rec_price
    
    # 월간 총 수익
    total_monthly_profit = smp_profit + rec_profit
    cumulative_profit += total_monthly_profit
    
    # ROI 체크
    if roi_year is None and cumulative_profit >= total_cost:
        roi_year = round(m / 12, 1)
        
    data_list.append({
        "연차": year_num,
        "월": month_idx + 1,
        "발전량(kWh)": int(monthly_gen),
        "SMP수익(원)": int(smp_profit),
        "REC발급(개)": issued_rec,
        "REC수익(원)": int(rec_profit),
        "총수익(원)": int(total_monthly_profit),
        "효율(%)": round(efficiency * 100, 1),
        "월라벨": f"{month_idx + 1}월"
    })

df = pd.DataFrame(data_list)

# -----------------------------------------------------------------------------
# 5. 차트 그리기 함수 (Altair 사용 - 막대 위 숫자 표시)
# -----------------------------------------------------------------------------
def make_bar_chart_with_text(data, x_col, y_col, x_label, y_label, color_hex, format_str=","):
    # 기본 막대 차트
    bars = alt.Chart(data).mark_bar(color=color_hex).encode(
        x=alt.X(x_col, title=x_label, sort=None),
        y=alt.Y(y_col, title=y_label),
        tooltip=[x_col, alt.Tooltip(y_col, format=format_str)]
    )
    # 막대 위 텍스트 레이블
    text = bars.mark_text(
        align='center',
        baseline='bottom',
        dy=-5,  # 막대 위로 살짝 띄우기
        fontSize=12
    ).encode(
        text=alt.Text(y_col, format=format_str)
    )
    return (bars + text).properties(height=400)

# -----------------------------------------------------------------------------
# 6. 메인 화면 출력
# -----------------------------------------------------------------------------
st.title(f"☀️ [{selected_region}] 태양광 수익 시뮬레이션")
st.markdown(f"**{selected_region}**에 **{capacity}kW** 설비 설치 시 예상되는 수익 분석 결과입니다.")

st.divider()

# 6-1. 핵심 지표 (Metrics)
col1, col2, col3, col4 = st.columns(4)
roi_display = f"{roi_year}년" if roi_year else "20년 초과"
avg_rec = round(df['REC발급(개)'].mean(), 1)
avg_sun = round(sum(region_data[selected_region])/12, 2)

col1.metric("💰 20년 총 예상 수익", f"{int(cumulative_profit):,} 원")
col2.metric("📅 자부담 회수기간 (ROI)", roi_display)
col3.metric("⚡ 월 평균 REC 발급", f"{avg_rec} 개")
col4.metric("☀️ 적용 일조시간 (평균)", f"{avg_sun} 시간")

st.divider()

# 6-2. 연차별 상세 분석 (슬라이더 & 탭)
st.subheader("📊 연차별 상세 분석")

# 연차 선택 슬라이더
target_year = st.slider("분석할 연차를 선택하세요 (1~20년)", 1, 20, 1)

# 선택된 연차 데이터 필터링
year_df = df[df['연차'] == target_year].copy()
current_eff = year_df['효율(%)'].iloc[0]

st.info(f"💡 **[{target_year}년차]** 예상 결과입니다. (모듈 효율 **{current_eff}%** 적용)")

# 탭 구성
tab1, tab2, tab3 = st.tabs(["📉 발전량 분석", "💸 수익금 분석", "📜 REC 상세"])

with tab1:
    st.markdown("##### 1월 ~ 12월 월간 예상 발전량 (kWh)")
    chart1 = make_bar_chart_with_text(year_df, '월라벨', '발전량(kWh)', '월', '발전량 (kWh)', '#3498DB')
    st.altair_chart(chart1, use_container_width=True)

with tab2:
    st.markdown("##### 1월 ~ 12월 월간 합산 수익금 (SMP + REC)")
    chart2 = make_bar_chart_with_text(year_df, '월라벨', '총수익(원)', '월', '수익금 (원)', '#2ECC71')
    st.altair_chart(chart2, use_container_width=True)

with tab3:
    st.markdown("##### 1월 ~ 12월 월간 REC 발급 개수 (이월 포함)")
    # REC는 라인+바 형태가 좋으나, 가독성을 위해 막대로 표현하되 색상을 다르게 함
    chart3 = make_bar_chart_with_text(year_df, '월라벨', 'REC발급(개)', '월', 'REC 개수', '#F1C40F')
    st.altair_chart(chart3, use_container_width=True)

st.divider()

# 6-3. 20년 장기 요약 (하단)
st.subheader(f"📈 [{selected_region}] 20년 장기 예상 결과")

# 연도별 데이터 집계
yearly_summary = df.groupby('연차').agg({
    '발전량(kWh)': 'sum',
    '총수익(원)': 'sum',
    '효율(%)': 'first'
}).reset_index()

# 발전량 단위를 MWh로 변환하여 시각화
yearly_summary['발전량(MWh)'] = (yearly_summary['발전량(kWh)'] / 1000).round(1)

st.markdown("##### 연간 예상 발전량 (MWh)")
chart_long = make_bar_chart_with_text(yearly_summary, '연차', '발전량(MWh)', '운영 연차', '발전량 (MWh)', '#004E8C', format_str=".1f")
st.altair_chart(chart_long, use_container_width=True)

st.markdown("##### 📋 연도별 상세 데이터 표")
# 표 스타일링 (천단위 콤마 등)
st.dataframe(
    yearly_summary.style.format({
        '발전량(kWh)': '{:,.0f}',
        '발전량(MWh)': '{:,.1f}',
        '총수익(원)': '{:,.0f} 원',
        '효율(%)': '{:.1f} %'
    }),
    use_container_width=True,
    hide_index=True
)
