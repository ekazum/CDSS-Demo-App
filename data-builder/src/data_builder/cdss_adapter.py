"""``CdssAdapter`` — the seam to CDSS.

Every CDSS import of the repository belongs in this module. CDSS selects
nothing and publishes nothing here: it lists the visits, rolls and explains
the ones asked for, judges the explanations, and names the run. The episodes
and the scores land in ``explanation.db`` under ``DATA_BUILDER_WORK_DIR``,
written by CDSS's own explanation store.

The job runs from the root of the CDSS repository, where CDSS finds its
configuration files.
"""

import logging
from pathlib import Path

from src.benchmark.registry import BenchmarkRegistry
from src.common.feature_layout import FeatureLayout
from src.common.features_config import FeaturesConfig
from src.common.llm_feature_text_reader import LLMFeatureTextReader
from src.explanation.explanation_config import ExplanationConfig
from src.explanation.explanation_store import ExplanationStore
from src.inference.inference_config import InferenceConfig
from src.inference.patient_index import Y1_COLUMN, PatientIndex
from src.llm.llm_config import LLMConfig
from src.rl_agent.agent_config import AgentConfig
from src.rl_agent.cost_config import CostConfig
from src.rl_agent.duration_config import DurationConfig
from src.rl_agent.evaluation.evaluation_manager import EvaluationManager
from src.rl_agent.evaluation.judge_task import JudgeTask

from data_builder.candidate import Candidate
from data_builder.data_builder_config import DataBuilderConfig

logger = logging.getLogger(__name__)

# Configuration files CDSS's own evaluation reads by these fixed paths.
INFERENCE_CONFIG = "config/inference.yaml"
EXPLANATION_CONFIG = "config/explanation.yaml"


class CdssAdapter:
    """Calls the CDSS code that lists, explains, judges and names a run."""

    def __init__(self, config: DataBuilderConfig) -> None:
        """Bind the record, the work directory and the CDSS configurations."""
        self._config = config
        self._record_dir = config.record_dir
        self._work_dir = config.work_dir
        self._registry = BenchmarkRegistry(self._record_dir.parent)
        self._inference = InferenceConfig.from_yaml(INFERENCE_CONFIG)
        self._explanation = ExplanationConfig.from_yaml(EXPLANATION_CONFIG)
        self._llm = LLMConfig.from_yaml(config.DATA_BUILDER_LLM_CONFIG)

    def candidates(self) -> list[Candidate]:
        """Every test-split ED visit, as CDSS's patient index lists them.

        Calls ``PatientIndex.all_visits()``; ``y1`` becomes ``label``.
        ``panels_recorded`` is the number of the visit's maskable features
        that hold text, from ``LLMFeatureTextReader.recorded_counts()``.
        """
        input_path = self._inference.input_path
        visits = PatientIndex(input_path,
                              self._inference.demographics_path).all_visits()
        reader = LLMFeatureTextReader(
            FeatureLayout.load(input_path), self._llm.LLM_FEATURES_DIR,
            row_ids=[visit["row_id"] for visit in visits])
        recorded = reader.recorded_counts()
        return [
            Candidate(row_id=visit["row_id"], label=visit["y1"],
                      age=visit["age"], gender=visit["gender"],
                      panels_recorded=recorded.get(visit["row_id"], 0))
            for visit in visits
        ]

    def explain(self, row_ids: list[int]) -> None:
        """Roll the visits to the end of their episodes and explain them.

        Opens the record through ``BenchmarkRegistry``, builds
        ``EvaluationManager`` from the record's configuration, and calls
        ``explain_rows`` with the rows absent from the store.
        """
        record = self._record_dir
        # The record's own configuration, writing its explanations to the
        # work directory instead of the record.
        agent_config = AgentConfig.from_yaml(
            self._registry.config_path(record),
        ).model_copy(update={"EXPLANATION_DIR": self._work_dir.resolve()})
        manager = EvaluationManager(
            agent_config=agent_config,
            reward_config=self._config.DATA_BUILDER_REWARD_CONFIG,
            combiner_config=self._config.DATA_BUILDER_COMBINER_CONFIG,
            features_config=FeaturesConfig.from_yaml(
                self._config.DATA_BUILDER_FEATURES_CONFIG),
            cost_config=CostConfig.from_yaml(self._registry.cost_path(record)),
            duration_config=DurationConfig.from_yaml(
                self._registry.duration_path(record)),
            llm_config=self._llm,
        )
        written = manager.explain_rows(row_ids)
        logger.info("CdssAdapter: %d of %d visits stored.", written, len(row_ids))

    def episode_states(self) -> dict[int, int | None]:
        """The stored episodes: ``row_id`` to the step count of its journey.

        ``None`` marks an episode stored without an explanation. Reads
        ``ExplanationStore.episodes()``.
        """
        return {
            int(episode["row_id"]): (len(episode["snapshot"]["steps"])
                                     if episode["account"] else None)
            for episode in ExplanationStore(self._work_dir).episodes()
        }

    def judge(self) -> None:
        """Score the stored explanations on every axis.

        Runs ``JudgeTask`` on the work directory; pairs already scored are
        left as they are.
        """
        JudgeTask(self._explanation, self._work_dir,
                  self._explanation.EXPLANATION_SEED).run()

    def run_identity(self) -> dict[str, str]:
        """The identity of the run, keyed by ``META_KEYS`` of ``CdssDataStore``.

        Read from the record's ``meta.json``, the CDSS commit, and the CDSS
        inference, explanation and LLM configurations. Raises
        ``FileNotFoundError`` for a directory that holds no record,
        ``ValueError`` when CDSS shows another outcome than the label of
        the candidates, and ``RuntimeError`` outside a CDSS checkout.
        """
        meta = self._registry.read_meta(self._record_dir)
        if "run_id" not in meta:
            raise FileNotFoundError(f"no CDSS run record at {self._record_dir}")
        outcomes = list(self._inference.INFERENCE_OUTCOMES)
        if outcomes != [Y1_COLUMN]:
            raise ValueError(
                f"INFERENCE_OUTCOMES must name {Y1_COLUMN} alone; got {outcomes}")
        commit = BenchmarkRegistry.git_commit()
        if commit is None:
            raise RuntimeError(
                "CDSS commit not found: run the job from the root of the CDSS repository")
        run_id = str(meta["run_id"])
        return {
            "run_id": run_id,
            "run_label": str(meta.get("label") or run_id),
            "cdss_commit": commit,
            "target": Y1_COLUMN,
            "explainer_model": self._llm.LLM_MODEL,
            "judge_model": Path(self._explanation.JUDGE_MODEL_PATH).name,
        }
