
import pandas as pd


def to_number(value):
    """Convert values to numbers while preserving missing data."""

    if pd.isna(value):
        return None

    if isinstance(value, str):
        value = value.replace(",", "").strip()

        if value == "":
            return None

        if value in {"-", ".", "..."}:
            return 0

    try:
        return float(value)
    except (ValueError, TypeError):
        return None


def is_republic_total(value):
    """Identify the Republic Total row."""

    if pd.isna(value):
        return False

    text = str(value).strip()
    return "اجمالي الجمهورية" in text


def get_education_row_type(governorate, residence):
    if is_republic_total(governorate):
        return "Republic Total"

    if not pd.isna(residence) and str(residence).strip() in {"الجملة", "جملة"}:
        return "Residence Total"

    return "Governorate"


def transform_education(df, sheet_name):
    """Transform education tables into long format."""

    data = df.iloc[6:].copy()
    data[[0, 1]] = data[[0, 1]].ffill()

    records = []

    for _, row in data.iterrows():
        governorate = row[0]
        residence = row[1]
        gender = row[2]

        if pd.isna(gender):
            continue

        row_type = get_education_row_type(governorate, residence)

        for col in range(3, 10):
            records.append({
                "source_sheet": sheet_name,
                "governorate": governorate,
                "occupation": None,
                "residence": residence,
                "gender": gender,
                "dimension": "Educational Status",
                "category_ar": df.iloc[4, col],
                "category_en": df.iloc[5, col],
                "sub_category_ar": None,
                "sub_category_en": None,
                "value": to_number(row[col]),
                "row_type": row_type
            })

        records.append({
            "source_sheet": sheet_name,
            "governorate": governorate,
            "occupation": None,
            "residence": residence,
            "gender": gender,
            "dimension": "Educational Status",
            "category_ar": "الإجمالي",
            "category_en": "Total",
            "sub_category_ar": None,
            "sub_category_en": None,
            "value": to_number(row[10]),
            "row_type": row_type
        })

    return pd.DataFrame(records)


def transform_employment(df):
    """Transform employment table into long format."""

    data = df.iloc[6:].copy()
    data[[0, 1]] = data[[0, 1]].ffill()

    records = []

    for _, row in data.iterrows():
        occupation = row[0]
        residence = row[1]
        gender = row[2]

        if pd.isna(gender):
            continue

        row_type = (
            "Occupation Total"
            if "اجمالي المهن" in str(occupation)
            else "Occupation Group"
        )
        for category_start in range(3, 13, 2):
            if category_start == 11:
                category_ar = "الإجمالي"
                category_en = "Total"
            else:
                category_ar_en = str(df.iloc[4, category_start])
                category_parts = category_ar_en.split("\n", 1)

                category_ar = category_parts[0].strip()
                category_en = (
                    category_parts[1].strip()
                    if len(category_parts) > 1
                    else category_ar
                )

            for offset in range(2):
                sub_category = str(df.iloc[5, category_start + offset])
                sub_parts = sub_category.split("\n", 1)

                sub_category_ar = sub_parts[0].strip()
                sub_category_en = (
                    sub_parts[1].strip()
                    if len(sub_parts) > 1
                    else sub_category_ar
                )

                if sub_category_en == "Ouside Establishments":
                    sub_category_en = "Outside Establishments"

                records.append({
                    "source_sheet": "table 10",
                    "governorate": None,
                    "occupation": occupation,
                    "residence": residence,
                    "gender": gender,
                    "dimension": "Employment Status",
                    "category_ar": category_ar,
                    "category_en": category_en,
                    "sub_category_ar": sub_category_ar,
                    "sub_category_en": sub_category_en,
                    "value": to_number(row[category_start + offset]),
                    "row_type": row_type
                })

    return pd.DataFrame(records)


def transform_appendix(df):
    """Transform Appendix 1 into long format."""

    data = df.iloc[7:34].copy()

    records = []

    for _, row in data.iterrows():
        governorate = row[0]

        if pd.isna(governorate):
            continue

        row_type = (
            "Republic Total"
            if is_republic_total(governorate)
            else "Governorate"
        )

        for indicator_start in range(1, 13, 3):
            indicator_header = str(df.iloc[4, indicator_start])
            indicator_parts = indicator_header.split("\n", 1)

            indicator_ar = indicator_parts[0].strip()
            indicator_en = (
                indicator_parts[1].strip()
                if len(indicator_parts) > 1
                else indicator_ar
            )

            for gender_offset in range(3):
                gender_header = str(df.iloc[5, indicator_start + gender_offset])
                gender_en = str(df.iloc[6, indicator_start + gender_offset])

                records.append({
                    "source_sheet": "ملحق 1",
                    "governorate": governorate,
                    "occupation": None,
                    "residence": None,
                    "gender": gender_header,
                    "dimension": indicator_en,
                    "category_ar": indicator_ar,
                    "category_en": indicator_en,
                    "sub_category_ar": gender_header,
                    "sub_category_en": gender_en,
                    "value": to_number(row[indicator_start + gender_offset]),
                    "row_type": row_type
                })

    return pd.DataFrame(records)


def transform_all(sheets):
    """Apply transformations to all four sheets."""

    results = [
        transform_education(sheets["table 2"], "table 2"),
        transform_employment(sheets["table 10"]),
        transform_education(sheets["table 18"], "table 18"),
        transform_appendix(sheets["ملحق 1"])
    ]

    return pd.concat(results, ignore_index=True)
