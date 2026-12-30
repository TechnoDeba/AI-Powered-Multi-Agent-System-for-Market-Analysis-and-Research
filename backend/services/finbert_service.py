from threading import Lock

import numpy as np
import onnxruntime as ort

from huggingface_hub import hf_hub_download
from transformers import AutoTokenizer


# --------------------------------------------------
# 1. MODEL CONFIGURATION
# --------------------------------------------------

MODEL_NAME = "tinylens/financial-sentiment-small"

MODEL_FILE = "onnx/model_quantized.onnx"

BATCH_SIZE = 2
MAX_LENGTH = 256

LABEL_MAPPING = {
    0: "positive",
    1: "negative",
    2: "neutral"
}


# --------------------------------------------------
# 2. FINANCIAL SENTIMENT SERVICE
# --------------------------------------------------

class FinBERTService:
    """
    Backward-compatible service interface.

    Uses TinyLens Financial Sentiment Small INT8
    with ONNX Runtime instead of PyTorch inference.
    """

    def __init__(self):

        print("Loading TinyLens INT8 financial sentiment model...")

        # --------------------------------------------------
        # DOWNLOAD / LOCATE MODEL
        # --------------------------------------------------

        model_path = hf_hub_download(
            repo_id=MODEL_NAME,
            filename=MODEL_FILE
        )

        # --------------------------------------------------
        # LOAD TOKENIZER
        # --------------------------------------------------

        self.tokenizer = AutoTokenizer.from_pretrained(
            MODEL_NAME
        )

        # --------------------------------------------------
        # CONFIGURE ONNX RUNTIME
        # --------------------------------------------------

        session_options = ort.SessionOptions()

        session_options.intra_op_num_threads = 1
        session_options.inter_op_num_threads = 1

        session_options.execution_mode = (
            ort.ExecutionMode.ORT_SEQUENTIAL
        )

        session_options.graph_optimization_level = (
            ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        )

        # --------------------------------------------------
        # LOAD QUANTIZED MODEL
        # --------------------------------------------------

        self.session = ort.InferenceSession(
            model_path,
            sess_options=session_options,
            providers=["CPUExecutionProvider"]
        )

        self.input_names = {
            item.name
            for item in self.session.get_inputs()
        }

        self.output_name = (
            self.session.get_outputs()[0].name
        )

        required_inputs = {
            "input_ids",
            "attention_mask"
        }

        if not required_inputs.issubset(self.input_names):

            raise RuntimeError(
                "Unexpected ONNX model inputs: "
                f"{self.input_names}"
            )

        print("TinyLens INT8 model loaded successfully.")
        print("Model:", MODEL_NAME)
        print("Provider:", self.session.get_providers())
        print("Maximum input length:", MAX_LENGTH)


    # --------------------------------------------------
    # 3. INTERNAL PREDICTION METHOD
    # --------------------------------------------------

    def _predict_batch(self, texts: list[str]) -> list[dict]:

        if not texts:
            return []

        # --------------------------------------------------
        # TOKENIZATION
        # --------------------------------------------------

        inputs = self.tokenizer(
            texts,
            return_tensors="np",
            truncation=True,
            padding=True,
            max_length=MAX_LENGTH
        )

        # ONNX graph expects input_ids and attention_mask.
        feeds = {
            name: inputs[name]
            for name in self.input_names
        }

        # --------------------------------------------------
        # ONNX INFERENCE
        # --------------------------------------------------

        logits = self.session.run(
            [self.output_name],
            feeds
        )[0]

        logits = np.asarray(
            logits,
            dtype=np.float32
        )

        if (
            logits.ndim != 2
            or logits.shape[0] != len(texts)
            or logits.shape[1] != len(LABEL_MAPPING)
        ):

            raise RuntimeError(
                "Unexpected sentiment model output shape: "
                f"{logits.shape}"
            )

        # --------------------------------------------------
        # SOFTMAX
        # --------------------------------------------------

        shifted_logits = (
            logits - np.max(
                logits,
                axis=1,
                keepdims=True
            )
        )

        exp_logits = np.exp(shifted_logits)

        probabilities = (
            exp_logits
            / np.sum(
                exp_logits,
                axis=1,
                keepdims=True
            )
        )

        # --------------------------------------------------
        # FORMAT RESULTS
        # --------------------------------------------------

        results = []

        for probability in probabilities:

            scores = {
                LABEL_MAPPING[index]: round(
                    float(probability[index]),
                    4
                )
                for index in range(len(probability))
            }

            predicted_sentiment = max(
                scores,
                key=scores.get
            )

            results.append({

                "sentiment": predicted_sentiment,

                "confidence": scores[predicted_sentiment],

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
                    "Initializing TinyLens financial sentiment "
                    "for the first time..."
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
