
import re
import pandas as pd


def clean_text(value):

    if pd.isna(value):
        return None

    text = str(value).strip()

    # Normalize whitespace
    text = re.sub(r"[ \t]+", " ", text)
    # Normalize Arabic letter variations
    text = text.replace("أ", "ا")
    text = text.replace("إ", "ا")
    text = text.replace("آ", "ا")
    text = text.replace("ى", "ي")

    # Remove trailing dashes and extra spaces
    text = re.sub(r"[-–—]+$", "", text).strip()

    return text


def clean_dataframe(df):
    """Clean text cells while preserving numeric values."""

    cleaned = df.copy()

    for column in cleaned.columns:
        cleaned[column] = cleaned[column].apply(
            lambda value: clean_text(value)
            if isinstance(value, str)
            else value
        )

    return cleaned
