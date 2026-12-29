"""``CdssAdapter`` — the seam to CDSS.

Every CDSS import of the repository belongs in this module. It reads what
finished runs saved — the explained episodes and the judge's scores — with
the labels and the patients of their visits, writes the combined episodes
and scores through CDSS's own explanation store, and names the file's
origin. Nothing is rolled, explained or judged here.

The job runs from the root of the CDSS repository, where CDSS finds its
configuration files.
"""

import logging
from pathlib import Path
from typing import Any

import numpy as np

from src.benchmark.registry import BenchmarkRegistry
from src.common.feature_layout import FeatureLayout
from src.common.llm_feature_text_reader import LLMFeatureTextReader
from src.explanation.explanation_config import ExplanationConfig
from src.explanation.explanation_store import ExplanationStore
from src.inference.inference_config import InferenceConfig
from src.inference.patient_index import PatientIndex
from src.llm.llm_config import LLMConfig

from data_builder.candidate import Candidate
from data_builder.data_builder_config import DataBuilderConfig

logger = logging.getLogger(__name__)

# CDSS configuration files, read by these fixed paths.
INFERENCE_CONFIG = "config/inference.yaml"
EXPLANATION_CONFIG = "config/explanation.yaml"
# Folder of a run's record that holds its explanation store.
EXPLANATION_DIR = "explanation"
# The labels of the test split, positionally aligned with its id file.
TEST_LABELS_FILE = "labels_test.npy"


class CdssAdapter:
    """Reads finished CDSS runs and writes their combined explanation store."""

    def __init__(self, config: DataBuilderConfig) -> None:
        """Bind the runs and load the CDSS configurations and the layout."""
        self._run_id = config.DATA_BUILDER_RUN_ID
        self._record_dirs = config.record_dirs
        self._survey_dirs = config.survey_dirs
        self._inference = InferenceConfig.from_yaml(INFERENCE_CONFIG)
        self._explanation = ExplanationConfig.from_yaml(EXPLANATION_CONFIG)
        self._llm = LLMConfig.from_yaml(config.DATA_BUILDER_LLM_CONFIG)
        self._layout = FeatureLayout.load(self._inference.input_path)

    def target_digits(self) -> dict[str, int]:
        """The digit of each configured target: its place among CDSS's label columns, from 1.

        Raises ``ValueError`` for a target that is no label column.
        """
        columns = self._label_columns()
        unknown = [target for target in self._record_dirs if target not in columns]
        if unknown:
            raise ValueError(f"targets {unknown} are not among the label columns {columns}")
        return {target: columns.index(target) + 1 for target in self._record_dirs}

    def saved(self, target: str) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """The episodes and the judge's scores of the target's run and, after them, of its survey record.

        Any: the rows of ``ExplanationStore``, with the decoded JSON snapshot.
        Raises ``FileNotFoundError`` for a directory without an explanation
        store and ``ValueError`` for a visit in both.
        """
        directories = [self._record_dirs[target] / EXPLANATION_DIR]
        if target in self._survey_dirs:
            directories.append(self._survey_dirs[target])
        episodes: list[dict[str, Any]] = []
        judged: list[dict[str, Any]] = []
        for directory in directories:
            # Checked first: opening the store would create an empty file.
            if not (directory / ExplanationStore.FILENAME).is_file():
                raise FileNotFoundError(f"no saved explanations of {target} at {directory}")
            store = ExplanationStore(directory)
            episodes.extend(store.episodes())
            judged.extend(store.judged())
        if len({episode["row_id"] for episode in episodes}) != len(episodes):
            raise ValueError(f"{target}: a visit is in both the run and its survey record")
        return episodes, judged

    def candidates(self, wanted: dict[str, list[int]]) -> dict[str, dict[int, Candidate]]:
        """The wanted visits of each target that have a true label of it.

        ``wanted`` maps a target to ``row_id``s; so does the result, to one
        ``Candidate`` each. A visit is left out when the target's label is
        undefined for it, or when CDSS's patient index does not list it.
        """
        labelled = {target: self._labels(target, ids) for target, ids in wanted.items()}
        row_ids = sorted({row_id for labels in labelled.values() for row_id in labels})
        index = PatientIndex(self._inference.input_path, self._inference.demographics_path)
        recorded = LLMFeatureTextReader(
            self._layout, self._llm.LLM_FEATURES_DIR, row_ids=row_ids).recorded_counts()
        found: dict[str, dict[int, Candidate]] = {}
        for target, labels in labelled.items():
            found[target] = {}
            for row_id, label in labels.items():
                visit = index.visit(row_id)
                if visit is not None:
                    found[target][row_id] = Candidate(
                        row_id=row_id, label=label, age=visit["age"], gender=visit["gender"],
                        panels_recorded=recorded.get(row_id, 0))
        return found

    @staticmethod
    def write(directory: Path, episodes: list[dict[str, Any]],
              judged: list[dict[str, Any]]) -> Path:
        """Write a new explanation store in ``directory``; return its path.

        Any: the rows of ``ExplanationStore``, as ``saved`` returns them.
        """
        (directory / ExplanationStore.FILENAME).unlink(missing_ok=True)
        store = ExplanationStore(directory)
        store.add_episodes(episodes)
        store.add_judged(judged)
        return store.path

    def run_identity(self) -> dict[str, str]:
        """The identity of the combined file, keyed by ``META_KEYS`` of ``CdssDataStore``.

        Raises ``FileNotFoundError`` for a directory that holds no run
        record and ``RuntimeError`` outside a CDSS checkout.
        """
        for record_dir in self._record_dirs.values():
            if "run_id" not in BenchmarkRegistry(record_dir.parent).read_meta(record_dir):
                raise FileNotFoundError(f"no CDSS run record at {record_dir}")
        commit = BenchmarkRegistry.git_commit()
        if commit is None:
            raise RuntimeError(
                "CDSS commit not found: run the job from the root of the CDSS repository")
        return {
            "run_id": self._run_id,
            "run_label": self._run_id,
            "cdss_commit": commit,
            "target": ", ".join(self._record_dirs),
            "explainer_model": Path(self._llm.LLM_MODEL).name,
            "judge_model": Path(self._explanation.JUDGE_MODEL_PATH).name,
        }

    def _label_columns(self) -> list[str]:
        """The label columns of CDSS, in the order of the label file."""
        return [str(name) for name in self._layout.meta["label_columns"]]

    def _labels(self, target: str, wanted: list[int]) -> dict[int, int]:
        """The target's true label of each wanted visit; a visit without one is absent."""
        input_path = self._inference.input_path
        row_ids = np.load(input_path / self._layout.ids_file("test"))
        column = self._label_columns().index(target)
        values = np.load(input_path / TEST_LABELS_FILE)[:, column]
        listed = set(wanted)
        return {int(row_id): int(value) for row_id, value in zip(row_ids, values)
                if int(row_id) in listed and not np.isnan(value)}
