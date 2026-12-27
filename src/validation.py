
import pandas as pd


def check_totals(data, keys, categories, total_name, test_name, tolerance=2):
    """Compare the sum of categories against the reported total."""

    pivot = data.pivot_table(
        index=keys,
        columns="category_en",
        values="value",
        aggfunc="first"
    )

    required = categories + [total_name]

    missing_columns = [col for col in required if col not in pivot.columns]

    if missing_columns:
        return {
            "test": test_name,
            "checked": 0,
            "failed": 0,
            "skipped": len(pivot),
            "status": "ERROR"
        }

    valid = pivot[required].dropna()

    difference = (
        valid[categories].sum(axis=1) - valid[total_name]
    ).abs()

    failed = difference[difference > tolerance]

    return {
        "test": test_name,
        "checked": len(valid),
        "failed": len(failed),
        "skipped": len(pivot) - len(valid),
        "status": "PASS" if failed.empty else "FAIL"
    }


def validate_education(df):
    """Validate education category totals."""

    results = []

    categories = [
        "Illetirate",
        "Read & Write",
        "Less than Intermediate",
        "General/ Azhari secondary",
        "Technical Secondary",
        "Above Intermediate",
        "University & Higher"
    ]

    for sheet in ["table 2", "table 18"]:
        data = df[df["source_sheet"] == sheet]

        result = check_totals(
            data=data,
            keys=["governorate", "residence", "gender"],
            categories=categories,
            total_name="Total",
            test_name=f"{sheet}: Education totals"
        )

        results.append(result)

    return results


def validate_employment(df):
    """Validate employment category totals."""

    data = df[df["source_sheet"] == "table 10"]

    categories = [
        "Employee",
        "Employer",
        "Self Employed",
        "Contributing family activity"
    ]

    results = []

    for sub_category in [
        "Inside Establishments",
        "Outside Establishments"
    ]:
        subset = data[
            data["sub_category_en"] == sub_category
        ]

        result = check_totals(
            data=subset,
            keys=["occupation", "residence", "gender"],
            categories=categories,
            total_name="Total",
            test_name=f"table 10: {sub_category}",
            tolerance=2
        )

        results.append(result)

    return results


def validate_appendix(df):
    """Validate labour force = employed + unemployed."""

    data = df[df["source_sheet"] == "ملحق 1"]

    pivot = data.pivot_table(
        index=["governorate", "gender"],
        columns="dimension",
        values="value",
        aggfunc="first"
    )

    required = ["Labour force", "Employed", "Unemployed"]

    valid = pivot[required].dropna()

    difference = (
        valid["Labour force"]
        - valid["Employed"]
        - valid["Unemployed"]
    ).abs()

    failed = difference[difference > 2]

    return {
        "test": "Appendix: Labour force consistency",
        "checked": len(valid),
        "failed": len(failed),
        "skipped": len(pivot) - len(valid),
        "status": "PASS" if failed.empty else "FAIL"
    }


def run_validation(df):
    """Run all validation checks."""

    results = validate_education(df)
    results.extend(validate_employment(df))
    results.append(validate_appendix(df))

    report = pd.DataFrame(results)

    print("\nVALIDATION REPORT")
    print(report.to_string(index=False))

    return report
