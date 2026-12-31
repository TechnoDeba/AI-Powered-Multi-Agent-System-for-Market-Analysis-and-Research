from pathlib import Path
from threading import Lock

import joblib


# --------------------------------------------------
# 1. MODEL CONFIGURATION
# --------------------------------------------------

MODEL_NAME = "marketmind/financial-sentiment-tfidf"

MODEL_PATH = (
    Path(__file__).resolve().parents[1]
    / "models"
    / "financial_sentiment_tfidf.joblib"
)

BATCH_SIZE = 16

LABELS = {
    "positive",
    "negative",
    "neutral"
}


# --------------------------------------------------
# 2. FINANCIAL SENTIMENT SERVICE
# --------------------------------------------------

class FinBERTService:
    """
    Backward-compatible sentiment service interface.

    Uses a lightweight TF-IDF + Logistic Regression
    classifier instead of neural-network inference.

    The original class name is retained to avoid
    breaking existing imports.
    """

    def __init__(self):

        print("Loading MarketMind TF-IDF sentiment model...")

        if not MODEL_PATH.is_file():
            raise FileNotFoundError(
                f"Sentiment model not found: {MODEL_PATH}"
            )

        self.model = joblib.load(MODEL_PATH)

        if not hasattr(self.model, "predict_proba"):
            raise RuntimeError(
                "Loaded sentiment model does not support "
                "probability predictions."
            )

        if not hasattr(self.model, "classes_"):
            raise RuntimeError(
                "Loaded sentiment model has no class labels."
            )

        self.classes = [
            str(label).lower()
            for label in self.model.classes_
        ]

        if set(self.classes) != LABELS or len(self.classes) != 3:
            raise RuntimeError(
                f"Unexpected sentiment classes: {self.classes}"
            )

        print("MarketMind TF-IDF sentiment model loaded.")
        print("Model:", MODEL_NAME)
        print("Model path:", MODEL_PATH)
        print("Classes:", self.classes)

    # --------------------------------------------------
    # 3. INTERNAL PREDICTION METHOD
    # --------------------------------------------------

    def _predict_batch(self, texts: list[str]) -> list[dict]:

        if not texts:
            return []

        probabilities = self.model.predict_proba(texts)

        if (
            probabilities.ndim != 2
            or probabilities.shape[0] != len(texts)
            or probabilities.shape[1] != len(self.classes)
        ):
            raise RuntimeError(
                "Unexpected sentiment model output shape: "
                f"{probabilities.shape}"
            )

        results = []

        for probability_row in probabilities:

            scores = {
                label: round(float(probability), 4)
                for label, probability in zip(
                    self.classes,
                    probability_row
                )
            }

            predicted_index = int(probability_row.argmax())

            predicted_sentiment = self.classes[predicted_index]

            results.append({
                "sentiment": predicted_sentiment,
                "confidence": round(
                    float(probability_row[predicted_index]),
                    4
                ),
                "sentiment_scores": scores,
                "model_name": MODEL_NAME
            })

        return results

    # --------------------------------------------------
    # 4. SINGLE TEXT SENTIMENT ANALYSIS
    # --------------------------------------------------

    def analyze_sentiment(self, text: str) -> dict:

        if not isinstance(text, str) or not text.strip():
            raise ValueError(
                "Input text cannot be empty."
            )

        results = self._predict_batch([text])

        return results[0]

    # --------------------------------------------------
    # 5. BATCH SENTIMENT ANALYSIS
    # --------------------------------------------------

    def analyze_batch(
        self,
        texts: list[str],
        batch_size: int = BATCH_SIZE
    ) -> list[dict]:

        if not isinstance(texts, list):
            raise TypeError(
                "Input must be a list of text strings."
            )

        if (
            not isinstance(batch_size, int)
            or isinstance(batch_size, bool)
            or batch_size < 1
        ):
            raise ValueError(
                "Batch size must be a positive integer."
            )

        if not texts:
            return []

        for index, text in enumerate(texts):

            if not isinstance(text, str) or not text.strip():
                raise ValueError(
                    f"Invalid or empty text at index {index}."
                )

        all_results = []

        for start in range(0, len(texts), batch_size):

            batch_texts = texts[
                start:start + batch_size
            ]

            batch_results = self._predict_batch(
                batch_texts
            )

            all_results.extend(batch_results)

        return all_results


# --------------------------------------------------
# 6. LAZY MODEL INITIALIZATION
# --------------------------------------------------

finbert_service = None

finbert_lock = Lock()


def get_finbert_service():

    global finbert_service

    if finbert_service is None:

        with finbert_lock:

            if finbert_service is None:

                print(
                    "Initializing MarketMind TF-IDF "
                    "sentiment model for the first time..."
                )

                finbert_service = FinBERTService()

    return finbert_service


# --------------------------------------------------
# 7. PUBLIC HELPER FUNCTIONS
# --------------------------------------------------

def analyze_financial_sentiment(text: str) -> dict:

    return get_finbert_service().analyze_sentiment(text)


def analyze_financial_sentiment_batch(
    texts: list[str],
    batch_size: int = BATCH_SIZE
) -> list[dict]:

    return get_finbert_service().analyze_batch(
        texts,
        batch_size
    )
