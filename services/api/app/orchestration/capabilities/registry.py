"""Central Capability Registry holding all available, typed capabilities."""

import logging
from typing import Any

from app.computer.workflow_reliability.capabilities import (
    CompileProcedureCapability,
    ExecuteProcedureCapability,
    ResumeExecutionCapability,
    StartRecordingCapability,
    StopRecordingCapability,
)
from app.orchestration.capabilities.automation import (
    WorkflowProposeTemplateCapability,
    WorkflowValidateConfigCapability,
)
from app.orchestration.capabilities.base import BaseCapability
from app.orchestration.capabilities.code_inspect import CodeInspectCapability
from app.orchestration.capabilities.coding import (
    CodeExplainCapability,
    CodeGenerateTestsCapability,
    CodeReviewStaticCapability,
)
from app.orchestration.capabilities.computer import (
    BrowserClickCapability,
    BrowserDownloadCapability,
    BrowserFillCapability,
    BrowserInspectDOMCapability,
    BrowserManageTabsCapability,
    BrowserNavigateCapability,
    BrowserPlanNavigationCapability,
    BrowserSubmitFormCapability,
    BrowserTakeScreenshotCapability,
    DesktopExecuteActionCapability,
    DesktopFindElementsCapability,
    DesktopInspectTreeCapability,
    DesktopInspectWindowCapability,
    DesktopInvokeCapability,
    DesktopListApplicationsCapability,
    DesktopListWindowsCapability,
    DesktopManageWindowCapability,
    DesktopPlanOperationCapability,
    DesktopSetValueCapability,
    HybridClickCapability,
    HybridExecuteCapability,
    HybridExecuteTaskCapability,
    HybridFallbackCapability,
    HybridObserveCapability,
    HybridProbeMethodsCapability,
    HybridResolveTargetCapability,
    HybridRouteActionCapability,
    HybridTypeCapability,
    StructuralParseAccessibilityTreeCapability,
    VisualCaptureDisplayCapability,
    VisualCaptureWindowCapability,
    VisualClickCapability,
    VisualDetectElementsCapability,
    VisualEnterTextCapability,
    VisualExecuteActionCapability,
    VisualFindTextCapability,
    VisualGroundCapability,
    VisualInspectImageMetadataCapability,
    VisualRunOCRCapability,
)
from app.orchestration.capabilities.creative_comms import (
    CreativeSceneSpecificationCapability,
    MarketAnalyzeSuppliedDataCapability,
    MsgClassifyMessageCapability,
    MsgDraftResponseCapability,
)
from app.orchestration.capabilities.data_transform import DataTransformCapability
from app.orchestration.capabilities.output_validate import OutputValidateCapability
from app.orchestration.capabilities.productivity import (
    DocDraftReportCapability,
    DocGenerateOutlineCapability,
    DocRewriteTextCapability,
    PresDraftSpeakerNotesCapability,
    PresGenerateOutlineCapability,
    SheetExplainFormulaCapability,
    SheetSummarizeTabularCapability,
)
from app.orchestration.capabilities.recruitment import (
    ClassifyApplicationFieldsCapability,
    DraftRecruiterReplyCapability,
    DraftResumeBulletsCapability,
    ExtractJobRequirementsCapability,
    GenerateInterviewQuestionsCapability,
    MatchSkillsCapability,
    NormalizeJobListingCapability,
    ParseSearchCriteriaCapability,
    SummarizeConversationCapability,
)
from app.orchestration.capabilities.research import (
    ResearchCompareSourcesCapability,
    ResearchExtractEvidenceCapability,
    ResearchSummarizeSourcesCapability,
)
from app.orchestration.capabilities.structured_extract import StructuredExtractCapability
from app.orchestration.capabilities.text_classify import TextClassifyCapability
from app.orchestration.capabilities.text_compare import TextCompareCapability
from app.orchestration.capabilities.text_summarize import TextSummarizeCapability
from app.orchestration.contracts import CapabilityDefinition
from app.recruitment.applications.completion.capabilities import (
    STAGE33_COMPLETION_CAPABILITIES,
)
from app.recruitment.applications.form_intelligence.capabilities import (
    STAGE32_FORM_CAPABILITIES,
)
from app.recruitment.applications.submission.capabilities import (
    STAGE34_SUBMISSION_CAPABILITIES,
)
from app.recruitment.applications.tracking.capabilities import (
    STAGE35_TRACKING_CAPABILITIES,
)

logger = logging.getLogger("autonom.orchestration.capabilities.registry")


class CapabilityRegistry:
    """Registry managing available capabilities and coordinating execution."""

    def __init__(self) -> None:
        self._capabilities: dict[str, BaseCapability] = {}
        self._register_default_capabilities()

    def _register_default_capabilities(self) -> None:
        defaults: list[BaseCapability] = [
            # 1. Stage 12 Baseline Capabilities
            TextSummarizeCapability(),
            TextClassifyCapability(),
            StructuredExtractCapability(),
            TextCompareCapability(),
            DataTransformCapability(),
            OutputValidateCapability(),
            CodeInspectCapability(),

            # 2. Recruitment Specialist Capabilities
            ExtractJobRequirementsCapability(),
            MatchSkillsCapability(),
            DraftResumeBulletsCapability(),
            NormalizeJobListingCapability(),
            ParseSearchCriteriaCapability(),
            ClassifyApplicationFieldsCapability(),
            SummarizeConversationCapability(),
            DraftRecruiterReplyCapability(),
            GenerateInterviewQuestionsCapability(),

            # 3. Coding Specialist Capabilities
            CodeExplainCapability(),
            CodeReviewStaticCapability(),
            CodeGenerateTestsCapability(),

            # 4. Research Specialist Capabilities
            ResearchSummarizeSourcesCapability(),
            ResearchExtractEvidenceCapability(),
            ResearchCompareSourcesCapability(),

            # 5. Productivity Specialist Capabilities
            DocGenerateOutlineCapability(),
            DocDraftReportCapability(),
            DocRewriteTextCapability(),
            SheetSummarizeTabularCapability(),
            SheetExplainFormulaCapability(),
            PresGenerateOutlineCapability(),
            PresDraftSpeakerNotesCapability(),

            # 6. Creative, Communication, and Market Intelligence Capabilities
            CreativeSceneSpecificationCapability(),
            MsgClassifyMessageCapability(),
            MsgDraftResponseCapability(),
            MarketAnalyzeSuppliedDataCapability(),

            # 7. Workflow Automation Capabilities
            WorkflowProposeTemplateCapability(),
            WorkflowValidateConfigCapability(),

            # 8. Computer and UI Inspection Capabilities
            VisualInspectImageMetadataCapability(),
            StructuralParseAccessibilityTreeCapability(),
            BrowserPlanNavigationCapability(),
            DesktopPlanOperationCapability(),
            BrowserNavigateCapability(),
            BrowserInspectDOMCapability(),
            BrowserClickCapability(),
            BrowserFillCapability(),
            BrowserDownloadCapability(),
            BrowserSubmitFormCapability(),
            BrowserTakeScreenshotCapability(),
            BrowserManageTabsCapability(),
            # Stage 17: Native Windows Structural Automation
            DesktopListApplicationsCapability(),
            DesktopListWindowsCapability(),
            DesktopInspectWindowCapability(),
            DesktopInspectTreeCapability(),
            DesktopFindElementsCapability(),
            DesktopInvokeCapability(),
            DesktopSetValueCapability(),
            DesktopManageWindowCapability(),
            DesktopExecuteActionCapability(),
            # Stage 18: Live Visual Computer Automation
            VisualCaptureDisplayCapability(),
            VisualCaptureWindowCapability(),
            VisualRunOCRCapability(),
            VisualFindTextCapability(),
            VisualDetectElementsCapability(),
            VisualGroundCapability(),
            VisualExecuteActionCapability(),
            VisualClickCapability(),
            VisualEnterTextCapability(),
            # Stage 19: Intelligent Hybrid Computer Automation
            HybridResolveTargetCapability(),
            HybridProbeMethodsCapability(),
            HybridRouteActionCapability(),
            HybridObserveCapability(),
            HybridExecuteCapability(),
            HybridClickCapability(),
            HybridTypeCapability(),
            HybridFallbackCapability(),
            HybridExecuteTaskCapability(),
            # Stage 20: Computer Action Recording & Workflow Reliability
            StartRecordingCapability(),
            StopRecordingCapability(),
            CompileProcedureCapability(),
            ExecuteProcedureCapability(),
            ResumeExecutionCapability(),
            # Stage 32: Intelligent Application Form Understanding (Read-Only Inspection & Mapping)
            *STAGE32_FORM_CAPABILITIES,
            # Stage 33: Autonomous Job Application Form Completion & Pre-Submission Verification
            *STAGE33_COMPLETION_CAPABILITIES,
            # Stage 34: Authorized Autonomous Job Application Submission & Reconciliation
            *STAGE34_SUBMISSION_CAPABILITIES,
            # Stage 35: Autonomous Application Tracking, Outcomes & Analytics
            *STAGE35_TRACKING_CAPABILITIES,
        ]
        for cap in defaults:
            self.register(cap)

    def register(self, capability: BaseCapability) -> None:
        """Register a new capability handler."""
        self._capabilities[capability.capability_id] = capability
        logger.debug("Registered capability: %s (v%s)", capability.capability_id, capability.version)

    def get(self, capability_id: str) -> BaseCapability | None:
        """Get capability handler by ID."""
        return self._capabilities.get(capability_id)

    def list_definitions(self) -> list[CapabilityDefinition]:
        """Return list of typed specifications for all registered capabilities."""
        return [cap.definition for cap in self._capabilities.values()]

    def list_ids(self) -> list[str]:
        """Return list of all registered capability IDs."""
        return list(self._capabilities.keys())

    async def execute(
        self,
        capability_id: str,
        input_data: dict[str, Any],
        context: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute a registered capability by ID with input data."""
        handler = self.get(capability_id)
        if not handler:
            raise KeyError(f"Capability '{capability_id}' not found in registry")
        return await handler.execute(input_data, context)


# Global singleton instance
_capability_registry: CapabilityRegistry | None = None


def get_capability_registry() -> CapabilityRegistry:
    """Return shared CapabilityRegistry singleton."""
    global _capability_registry
    if _capability_registry is None:
        _capability_registry = CapabilityRegistry()
    return _capability_registry
