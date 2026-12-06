import os
import json
import numpy as np
import pandas as pd
from scipy import stats
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import plotly.express as px
import plotly.graph_objects as go


class PipelineError(Exception):
    """Custom exception for readable pipeline error handling."""
    pass


def load_dataset(filepath):
    """Stage 1: Load the approved CSV dataset and verify required columns."""
    if not os.path.exists(filepath):
        raise PipelineError(f"Dataset file not found at: {filepath}")

    try:
        df = pd.read_csv(filepath)
    except Exception as e:
        raise PipelineError(f"Failed to read CSV file: {str(e)}")

    required_cols = ['year', 'month', 'day', 'hour', 'CO', 'TEMP', 'PRES', 'DEWP', 'WSPM', 'station']
    missing_cols = [col for col in required_cols if col not in df.columns]
    if missing_cols:
        raise PipelineError(f"Dataset is missing required columns: {', '.join(missing_cols)}")

    return df


def standardize_data(df):
    """Stage 2: Convert numeric/date fields, normalize units, and record conversion failures."""
    df = df.copy()
    conversion_failures = {}

    numeric_cols = ['CO', 'TEMP', 'PRES', 'DEWP', 'WSPM']
    for col in numeric_cols:
        before_na = int(df[col].isna().sum())
        df[col] = pd.to_numeric(df[col], errors='coerce')
        after_na = int(df[col].isna().sum())
        conversion_failures[col] = after_na - before_na

    df['timestamp'] = pd.to_datetime(
        df[['year', 'month', 'day', 'hour']],
        errors='coerce'
    )
    conversion_failures['timestamp'] = int(df['timestamp'].isna().sum())

    return df, conversion_failures


def filter_subset(df, station_name='Aotizhongxin', target_year=2016):
    """Stage 3: Apply unique filter (Station = Aotizhongxin, Year = 2016)."""
    filtered = df[(df['station'] == station_name) & (df['year'] == target_year)].copy()
    if filtered.empty:
        raise PipelineError(f"Filter yielded 0 rows for station='{station_name}' and year={target_year}.")
    return filtered


def clean_data(df, conversion_failures):
    """Stage 4: Handle missing values, remove duplicates, flag invalid values, and assign groups."""
    initial_rows = len(df)
    missing_before = df[['CO', 'TEMP', 'PRES', 'DEWP', 'WSPM', 'timestamp']].isna().sum().to_dict()
    missing_before = {k: int(v) for k, v in missing_before.items()}

    df_dedup = df.drop_duplicates(subset=['timestamp', 'station']).copy()
    duplicates_removed = initial_rows - len(df_dedup)

    invalid_mask = (df_dedup['CO'] < 0) | (df_dedup['WSPM'] < 0)
    invalid_removed = int(invalid_mask.sum())
    df_valid = df_dedup[~invalid_mask].copy()

    core_cols = ['timestamp', 'CO', 'TEMP', 'WSPM', 'PRES']
    df_clean = df_valid.dropna(subset=core_cols).copy()
    missing_rows_dropped = len(df_valid) - len(df_clean)

    df_clean = df_clean.sort_values('timestamp').reset_index(drop=True)

    def assign_season(month):
        if month in (12, 1, 2):
            return 'Winter (DJF)'
        elif month in (6, 7, 8):
            return 'Summer (JJA)'
        elif month in (3, 4, 5):
            return 'Spring (MAM)'
        else:
            return 'Autumn (SON)'

    df_clean['season'] = df_clean['month'].apply(assign_season)
    df_clean['month_name'] = df_clean['timestamp'].dt.strftime('%Y-%m (%b)')
    df_clean['date_str'] = df_clean['timestamp'].dt.strftime('%Y-%m-%d')

    cleaning_summary = {
        'initial_filtered_rows': int(initial_rows),
        'duplicates_removed': int(duplicates_removed),
        'invalid_values_removed': int(invalid_removed),
        'missing_rows_dropped': int(missing_rows_dropped),
        'final_clean_rows': int(len(df_clean)),
        'missing_counts_by_column': missing_before,
        'conversion_failures': conversion_failures,
        'imputation_rule': 'Listwise deletion of incomplete rows to preserve measured sensor integrity without synthetic interpolation.'
    }

    return df_clean, cleaning_summary


def compute_statistics(df_clean):
    """Stage 5: Compute required statistics using NumPy (ddof=1 for sample metrics)."""
    if len(df_clean) < 10:
        raise PipelineError("Insufficient clean observations (<10) to perform reliable statistical analysis.")

    variables = {
        'CO': 'ug/m^3',
        'TEMP': 'deg C',
        'WSPM': 'm/s'
    }

    descriptive_stats = {}
    distribution_stats = {}
    outlier_stats = {}

    for var, unit in variables.items():
        arr = df_clean[var].to_numpy(dtype=float)
        n = int(len(arr))

        mean_val = float(np.mean(arr))
        median_val = float(np.median(arr))
        std_val = float(np.std(arr, ddof=1))
        var_val = float(np.var(arr, ddof=1))

        descriptive_stats[var] = {
            'unit': unit,
            'count': n,
            'mean': round(mean_val, 3),
            'median': round(median_val, 3),
            'std_ddof1': round(std_val, 3),
            'variance_ddof1': round(var_val, 3)
        }

        q25 = float(np.percentile(arr, 25))
        q75 = float(np.percentile(arr, 75))
        iqr_val = q75 - q25
        min_val = float(np.min(arr))
        max_val = float(np.max(arr))
        skew_val = float(stats.skew(arr, bias=False))

        distribution_stats[var] = {
            'unit': unit,
            'q25': round(q25, 3),
            'q75': round(q75, 3),
            'iqr': round(iqr_val, 3),
            'range': round(max_val - min_val, 3),
            'min': round(min_val, 3),
            'max': round(max_val, 3),
            'skewness': round(skew_val, 3)
        }

        lower_bound = q25 - 1.5 * iqr_val
        upper_bound = q75 + 1.5 * iqr_val
        outliers = arr[(arr < lower_bound) | (arr > upper_bound)]

        outlier_stats[var] = {
            'unit': unit,
            'lower_fence': round(lower_bound, 3),
            'upper_fence': round(upper_bound, 3),
            'outlier_count': int(len(outliers)),
            'outlier_pct': round((len(outliers) / n) * 100, 2)
        }

    co_arr = df_clean['CO'].to_numpy(dtype=float)
    temp_arr = df_clean['TEMP'].to_numpy(dtype=float)
    wspm_arr = df_clean['WSPM'].to_numpy(dtype=float)

    r_co_temp, p_co_temp = stats.pearsonr(co_arr, temp_arr)
    r_co_wspm, p_co_wspm = stats.pearsonr(co_arr, wspm_arr)

    correlations = {
        'CO_vs_TEMP': {
            'pearson_r': round(float(r_co_temp), 4),
            'p_value': float(f"{p_co_temp:.4e}"),
            'interpretation': 'Negative correlation: lower surface temperatures coincide with elevated CO concentrations.'
        },
        'CO_vs_WSPM': {
            'pearson_r': round(float(r_co_wspm), 4),
            'p_value': float(f"{p_co_wspm:.4e}"),
            'interpretation': 'Negative correlation: low wind speeds (stagnant air) coincide with higher CO accumulation.'
        }
    }

    group_comparison = {}
    for grp in ('Winter (DJF)', 'Summer (JJA)'):
        sub = df_clean[df_clean['season'] == grp]['CO'].to_numpy(dtype=float)
        group_comparison[grp] = {
            'count': int(len(sub)),
            'mean_CO': round(float(np.mean(sub)), 3),
            'median_CO': round(float(np.median(sub)), 3),
            'std_CO_ddof1': round(float(np.std(sub, ddof=1)), 3),
            'iqr_CO': round(float(np.percentile(sub, 75) - np.percentile(sub, 25)), 3)
        }

    return {
        'ddof_note': 'Sample statistics computed using ddof=1.',
        'descriptive': descriptive_stats,
        'distribution': distribution_stats,
        'outliers': outlier_stats,
        'correlations': correlations,
        'group_comparison': group_comparison
    }


def generate_visualizations(df_clean, stats_dict, static_dir, anim_dir):
    """Stage 6: Generate 3 static PNG plots and 2 playable Plotly HTML animations."""
    os.makedirs(static_dir, exist_ok=True)
    os.makedirs(anim_dir, exist_ok=True)

    # --- STATIC GRAPH 1: Histogram of CO Concentration ---
    fig1, ax1 = plt.subplots(figsize=(8, 4.8), dpi=150)
    co_vals = df_clean['CO'].to_numpy()
    ax1.hist(co_vals, bins=45, color="#2F0000", edgecolor='white', alpha=0.85)
    mean_co = stats_dict['descriptive']['CO']['mean']
    med_co = stats_dict['descriptive']['CO']['median']
    ax1.axvline(mean_co, color="#D90202", linestyle='--', linewidth=2, label=f'Mean: {mean_co} ug/m³')
    ax1.axvline(med_co, color="#3B0505", linestyle='-', linewidth=2, label=f'Median: {med_co} ug/m³')
    ax1.set_title('Static Graph 1: Distribution of Hourly CO Concentration (Aotizhongxin, 2016)', fontsize=11, fontweight='bold')
    ax1.set_xlabel('Carbon Monoxide Concentration (ug/m³)', fontsize=10)
    ax1.set_ylabel('Frequency (Hours)', fontsize=10)
    ax1.legend()
    ax1.grid(axis='y', linestyle=':', alpha=0.6)
    plt.tight_layout()
    fig1.savefig(os.path.join(static_dir, 'static_1_co_histogram.png'))
    plt.close(fig1)

    # --- STATIC GRAPH 2: Boxplot Comparing Winter (DJF) vs Summer (JJA) ---
    fig2, ax2 = plt.subplots(figsize=(8, 4.8), dpi=150)
    winter_co = df_clean[df_clean['season'] == 'Winter (DJF)']['CO'].to_numpy()
    summer_co = df_clean[df_clean['season'] == 'Summer (JJA)']['CO'].to_numpy()
    bp = ax2.boxplot(
        [winter_co, summer_co],
        tick_labels=['Winter (Dec-Feb)', 'Summer (Jun-Aug)'],
        patch_artist=True,
        medianprops=dict(color='#D95F02', linewidth=2)
    )
    bp['boxes'][0].set_facecolor('#5E81AC')
    bp['boxes'][1].set_facecolor('#EBCB8B')
    ax2.set_title('Static Graph 2: Seasonal Comparison of CO Concentration (Winter vs. Summer, 2016)', fontsize=11, fontweight='bold')
    ax2.set_ylabel('Carbon Monoxide Concentration (ug/m³)', fontsize=10)
    ax2.grid(axis='y', linestyle=':', alpha=0.6)
    plt.tight_layout()
    fig2.savefig(os.path.join(static_dir, 'static_2_season_boxplot.png'))
    plt.close(fig2)

    # --- STATIC GRAPH 3: Scatter Plot of CO vs Surface Temperature colored by Wind Speed ---
    fig3, ax3 = plt.subplots(figsize=(8, 4.8), dpi=150)
    sc = ax3.scatter(
        df_clean['TEMP'], df_clean['CO'],
        c=df_clean['WSPM'], cmap='viridis_r', alpha=0.45, s=14
    )
    cbar = plt.colorbar(sc, ax=ax3)
    cbar.set_label('Wind Speed WSPM (m/s)', fontsize=9)
    m, b = np.polyfit(df_clean['TEMP'], df_clean['CO'], 1)
    x_line = np.linspace(df_clean['TEMP'].min(), df_clean['TEMP'].max(), 100)
    r_val = stats_dict["correlations"]["CO_vs_TEMP"]["pearson_r"]
    ax3.plot(x_line, m * x_line + b, color='#D95F02', linewidth=2, label=f'Linear Fit (r = {r_val})')
    ax3.set_title('Static Graph 3: CO Concentration vs. Surface Temperature & Wind Speed (2016)', fontsize=11, fontweight='bold')
    ax3.set_xlabel('Surface Temperature (°C)', fontsize=10)
    ax3.set_ylabel('Carbon Monoxide Concentration (ug/m³)', fontsize=10)
    ax3.legend()
    ax3.grid(True, linestyle=':', alpha=0.5)
    plt.tight_layout()
    fig3.savefig(os.path.join(static_dir, 'static_3_temp_co_scatter.png'))
    plt.close(fig3)

    # --- ANIMATION 1: Monthly Progression of CO vs Temperature (Plotly Express) ---
    df_anim1 = df_clean.sort_values(['month', 'day', 'hour']).copy()
    fig_anim1 = px.scatter(
        df_anim1,
        x='TEMP',
        y='CO',
        animation_frame='month_name',
        color='WSPM',
        color_continuous_scale='Viridis_r',
        range_x=[df_clean['TEMP'].min() - 2, df_clean['TEMP'].max() + 2],
        range_y=[0, df_clean['CO'].max() * 1.05],
        labels={
            'TEMP': 'Surface Temperature (°C)',
            'CO': 'CO Concentration (ug/m³)',
            'WSPM': 'Wind Speed (m/s)',
            'month_name': 'Month (2016)'
        },
        title='Animation 1: Monthly Evolution of CO vs. Temperature & Wind Speed (Aotizhongxin, 2016)'
    )
    fig_anim1.update_layout(template='plotly_white', height=480)
    fig_anim1.write_html(os.path.join(anim_dir, 'anim_1_monthly_scatter.html'), include_plotlyjs='cdn')

    # --- ANIMATION 2: Cumulative Daily Mean CO Trend (Plotly Graph Objects) ---
    daily_df = df_clean.groupby(['month', 'month_name', 'date_str'], as_index=False).agg(
        daily_mean_co=('CO', 'mean'),
        daily_mean_temp=('TEMP', 'mean')
    ).sort_values('date_str')

    months_ordered = daily_df['month_name'].unique().tolist()
    frames = list()
    for i, m_label in enumerate(months_ordered):
        sub_df = daily_df[daily_df['month'] <= (i + 1)]
        frames.append(go.Frame(
            data=[go.Scatter(
                x=sub_df['date_str'],
                y=sub_df['daily_mean_co'],
                mode='lines+markers',
                line=dict(color='#2E6F40', width=2),
                marker=dict(size=5, color='#D95F02')
            )],
            name=m_label
        ))

    init_df = daily_df[daily_df['month'] == 1]
    fig_anim2 = go.Figure(
        data=[go.Scatter(
            x=init_df['date_str'],
            y=init_df['daily_mean_co'],
            mode='lines+markers',
            line=dict(color='#2E6F40', width=2),
            marker=dict(size=5, color='#D95F02'),
            name='Daily Mean CO'
        )],
        layout=go.Layout(
            title='Animation 2: Cumulative Daily Mean CO Trajectory Across 2016 (ug/m³)',
            xaxis=dict(title='Date (2016)', range=[daily_df['date_str'].min(), daily_df['date_str'].max()]),
            yaxis=dict(title='Daily Mean CO (ug/m³)', range=[0, daily_df['daily_mean_co'].max() * 1.1]),
            template='plotly_white',
            height=480,
            updatemenus=[dict(
                type='buttons',
                showactive=False,
                y=1.15,
                x=0.0,
                xanchor='left',
                buttons=[
                    dict(label='Play', method='animate', args=[None, {'frame': {'duration': 600, 'redraw': True}, 'fromcurrent': True}]),
                    dict(label='Pause', method='animate', args=[[None], {'frame': {'duration': 0, 'redraw': False}, 'mode': 'immediate'}])
                ]
            )]
        ),
        frames=frames
    )
    fig_anim2.write_html(os.path.join(anim_dir, 'anim_2_cumulative_trend.html'), include_plotlyjs='cdn')

def run_full_pipeline(base_dir):
    """Master orchestrator that executes Stages 1-8 and saves outputs."""
    data_path = os.path.join(base_dir, 'data', 'PRSA_Data_Aotizhongxin_20130301-20170228.csv')
    static_dir = os.path.join(base_dir, 'outputs', 'static')
    anim_dir = os.path.join(base_dir, 'outputs', 'animations')
    tables_dir = os.path.join(base_dir, 'outputs', 'tables')
    os.makedirs(tables_dir, exist_ok=True)

    raw_df = load_dataset(data_path)
    std_df, conv_failures = standardize_data(raw_df)
    filtered_df = filter_subset(std_df, station_name='Aotizhongxin', target_year=2016)
    clean_df, cleaning_summary = clean_data(filtered_df, conv_failures)
    stats_dict = compute_statistics(clean_df)
    generate_visualizations(clean_df, stats_dict, static_dir, anim_dir)

    clean_csv_path = os.path.join(tables_dir, 'cleaned_aotizhongxin_2016.csv')
    clean_df.to_csv(clean_csv_path, index=False)

    preview_cols = ['timestamp', 'station', 'CO', 'TEMP', 'WSPM', 'PRES', 'season']
    preview_df = clean_df[preview_cols].head(10).copy()
    preview_df['timestamp'] = preview_df['timestamp'].astype(str)

    results_payload = {
        'topic_id': 'ENV-01',
        'project_title': 'Surface Meteorological Conditions and Carbon Monoxide (CO) Accumulation Analysis in Aotizhongxin (2016)',
        'dataset_source': 'Beijing Multi-Site Air-Quality Data Set (UCI / Kaggle - Aotizhongxin Station)',
        'filter_description': 'Station == "Aotizhongxin" AND Year == 2016',
        'cleaning_summary': cleaning_summary,
        'statistics': stats_dict,
        'preview_rows': preview_df.to_dict(orient='records')
    }

    summary_json_path = os.path.join(tables_dir, 'analysis_results.json')
    with open(summary_json_path, 'w', encoding='utf-8') as f:
        json.dump(results_payload, f, indent=4)

    return results_payload

if __name__ == '__main__':
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    output = run_full_pipeline(project_root)
    print("Pipeline executed successfully!")
    print("Final clean rows:", output['cleaning_summary']['final_clean_rows'])
    print("CO Descriptive Stats:", output['statistics']['descriptive']['CO'])
