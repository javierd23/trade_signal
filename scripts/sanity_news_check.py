from pandas import Timestamp
import pandas as pd
from news import sentiment_score, aggregate_news_bias, classify_news

rows = [
    {"datetime": Timestamp.utcnow(), "headline": "Company beats earnings expectations", "summary": "", "source": "Reuters", "url": ""},
    {"datetime": Timestamp.utcnow(), "headline": "Regulatory probe raises concerns", "summary": "", "source": "Unknown", "url": ""},
    {"datetime": Timestamp.utcnow(), "headline": "Strong guidance lifts outlook", "summary": "", "source": "Bloomberg", "url": ""},
]
df = pd.DataFrame(rows)

bias = aggregate_news_bias(df)
print("weighted_bias:", round(bias, 4), "| class:", classify_news(bias))

print("single headline scores (no weighting):")
for t in df["headline"].tolist():
    print(f"  {t!r} -> {round(sentiment_score(t), 4)}")