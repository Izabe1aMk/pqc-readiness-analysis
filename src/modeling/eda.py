import matplotlib.pyplot as plt

from src.config import DOMAIN, TARGET, np, pd


def chart(series, title, path, horizontal=False):
    fig, ax = plt.subplots(figsize=(9, 5))
    if horizontal:
        series.plot.barh(ax=ax)
    else:
        series.plot.bar(ax=ax, rot=25)
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def eda(a):
    """Descriptive analysis; use the complete candidate denominator for coverage."""
    df = pd.read_csv(a.out / "data/audit" / "quality_audit_all.csv", low_memory=False)
    clean = pd.read_csv(a.out / "data/processed" / "ml_dataset.csv", low_memory=False)
    df["usable_label"] = df[DOMAIN].isin(clean[DOMAIN])
    df["positive"] = df[DOMAIN].isin(clean.loc[clean[TARGET] == 1, DOMAIN])
    for name, cols in [
        ("sector", ["sector"]),
        ("region", ["region"]),
        ("country", ["country"]),
        ("sector_region", ["sector", "region"]),
    ]:
        tab = df.groupby(cols, dropna=False).agg(
            candidates=(DOMAIN, "size"),
            labeled=("usable_label", "sum"),
            positive=("positive", "sum"),
        )
        tab["coverage"] = tab.labeled / tab.candidates
        tab["pqc_rate_among_labeled"] = tab.positive / tab.labeled.replace(0, np.nan)
        tab.to_csv(a.out / "results/metrics" / f"eda_{name}.csv")
        if name in ["sector", "region"]:
            chart(
                tab.coverage,
                "Conclusive coverage by " + name,
                a.out / "results/figures" / f"coverage_{name}.png",
                True,
            )
    tab = (
        clean.assign(
            provider=clean.measurement_edge_provider.fillna("Unrecognized provider")
        )
        .groupby("provider")
        .agg(labeled=(TARGET, "size"), positive=(TARGET, "sum"))
    )
    tab["observed_pqc_rate"] = tab.positive / tab.labeled
    tab.to_csv(a.out / "results/metrics" / "eda_provider.csv")
    chart(
        tab.observed_pqc_rate.sort_values(),
        "Observed PQC rate by recognized provider",
        a.out / "results/figures" / "pqc_provider.png",
        True,
    )
    chart(
        clean[TARGET].value_counts().sort_index(),
        "Conclusive target distribution",
        a.out / "results/figures" / "class_distribution.png",
    )
    chart(
        clean.metadata_status.value_counts(),
        "Metadata evidence status (labeled rows)",
        a.out / "results/figures" / "metadata_quality.png",
        True,
    )
    chart(
        df.measurement_lookup_status.value_counts(),
        "Measurement lookup status (all candidates)",
        a.out / "results/figures" / "lookup_status.png",
        True,
    )
    print("EDA saved: descriptive rates for this quota sample, not global prevalence.")
