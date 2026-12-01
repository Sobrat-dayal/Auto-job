/**
 * Typed API Client for AUTONOM Backend Service
 */

import type {
  AllSettingsResponse,
  BackupManifest,
  CredentialStatus,
  EventEnvelope,
  IntegrationConfigurationResponse,
  ProfileSummary,
  RestoreResponse,
  SettingsExportPayload,
  SettingsImportPayload,
  SettingsSchemaMetadataResponse,
  StorageHealth,
  StorageStatus,
  SystemCapabilitiesResponse,
  SystemStatusResponse,
  TaskCancelResponse,
  TaskCreateRequest,
  TaskListResponse,
  TaskResponse,
  TaskResultResponse,
  WorkerListResponse,
  AIUsageSummary,
  HardwareTelemetry,
  InferenceRequest,
  InferenceResponse,
  ModelInfo,
  ProviderHealth,
  ProviderSummary,
  RoutingDecision,
  AIRoutingPreference,
  TaskCategory,
  AgentDefinition,
  AgentManifest,
  AgentStatusResponse,
  AgentConfigurationUpdate,
  AgentExecutionHistoryItem,
  CapabilityDefinition,
  DAGVisualizationData,
  OrchestrationStats,
  WorkflowCreateRequest,
  WorkflowReplanRequest,
  WorkflowResponse,
  WorkflowStatus,
  WorkflowSummary,
  ApprovalMode,
  ApprovalRequest,
  AuthorizationDecision,
  AuthorizationGrant,
  AuthorizationPolicy,
  EmergencyStopState,
  GrantType,
  PermissionCategory,
  RiskLevel,
  SecurityAuditEntry,
  MemoryRecord,
  MemorySearchResponse,
  MemoryStatsResponse,
  MemoryConflict,
  ProceduralMemory,
  SearchMode,
  MemoryType,
  MemoryScope,
  BrowserRuntimeStatus,
  BrowserSessionSummary,
  BrowserSessionResponse,
  BrowserSessionCreateRequest,
  BrowserNavigateRequest,
  BrowserNavigateResponse,
  DOMInspectionRequest,
  DOMInspectionResponse,
  BrowserActionRequest,
  BrowserActionResponse,
  BrowserBatchActionsRequest,
  BrowserBatchActionsResponse,
  BrowserScreenshotRequest,
  BrowserScreenshotResponse,
  BrowserTabInfo,
  BrowserTabCreateRequest,
  BrowserProfileResponse,
  BrowserProfileCreateRequest,
  BrowserDownloadResponse,
  BrowserTaskResponse,
  BrowserTaskCreateRequest,
  DesktopSessionInfo,
  DesktopApplicationInfo,
  WindowInfo,
  WindowManageAction,
  InspectionOptions,
  UITreeSnapshot,
  ElementQuery,
  UIElementInfo,
  DesktopActionRequest,
  DesktopActionResult,
  DesktopTaskRequest,
  DesktopTaskResponse,
  DesktopDiagnosticsInfo,
  DisplayInfo,
  OCRResult,
  OCRLine,
  VisualElementDetection,
  VisualGroundingResult,
  VisualActionRequest,
  VisualActionResult,
  VisualDiagnosticsInfo,
  CaptureSessionCreateRequest,
  CaptureSessionResponse,
  VisualTaskRequest,
  VisualTaskResponse,
  InteractionMethod,
  InteractionTarget,
  CapabilityProbe,
  ObservationRequest,
  InteractionObservation,
  InteractionAction,
  InteractionResult,
  RoutingDecisionRecord,
  HybridTaskRequest,
  HybridTaskResponse,
  HybridDiagnosticsInfo,
  RecordingSession,
  StartRecordingRequest,
  RecordedAction,
  ReusableProcedure,
  CompileProcedureRequest,
  PreflightReport,
  ProcedureExecution,
  ExecutionCheckpoint,
  RecoveryPlan,
  ReliabilityDiagnosticsInfo,
  ReplayMode,
  ApplicantProfile,
  EducationRecord,
  EmploymentRecord,
  SkillItem,
  ProjectRecord,
  CertificationRecord,
  EvidenceMetadata,
  ApplicantClaim,
  ProfileConflict,
  ImportJob,
  DataQualityReport,
  ProfileSnapshot,
  ProfileVersionRecord,
  GitHubConnection,
  GitHubDiagnostics,
  GitHubStatusSummary,
  RepositoryMetadata,
  TechnologyFinding,
  RepositoryArchitecture,
  CommitEvidence,
  PullRequestEvidence,
  ContributionFinding,
  CandidateSkill,
  CandidateProject,
  SyncJobRecord,
  SourceTreeEntry,
  FileContentSnippet,
  ConnectGitHubRequest,
  ManualRepoRequest,
  SelectRepoRequest,
  ConfirmCandidateRequest,
  ResumeDocument,
  ResumeCreateRequest,
  ResumeUpdateRequest,
  ResumeVersionRecord,
  JobDescriptionSnapshot,
  JobDescriptionParseRequest,
  RequirementEvidenceMapping,
  ResumeTailorRequest,
  ATSReadabilityReport,
  ResumeTemplateDefinition,
  ExportArtifact,
  ResumeExportRequest,
  PortfolioDocument,
  PortfolioCreateRequest,
  PortfolioUpdateRequest,
  ResumeOverviewStats,
  WritingOverviewStats,
  CoverLetterDocument,
  CoverLetterTemplateDefinition,
  CoverLetterVersionRecord,
  ApplicationQuestionRecord,
  ApplicationAnswer,
  ApplicationQuestionSet,
  AnswerLibraryEntry,
  MissingInformationItem,
  SensitiveDecisionItem,
  ConflictItem,
  ApplicationWritingPackage,
  CoverLetterCreateRequest,
  CoverLetterUpdateRequest,
  CoverLetterGenerateRequest,
  CoverLetterExportRequest,
  ParagraphRewriteRequest,
  QuestionParseRequest,
  QuestionSetCreateRequest,
  AnswerUpdateRequest,
  AnswerLibraryCreateRequest,
  AnswerLibraryUpdateRequest,
  AnswerReusePreviewRequest,
  UserAttestationRequest,
  WritingPackageCreateRequest,
  CareerStrategy,
  CareerPreferenceProfile,
  JobOpportunityContext,
  RecruitmentDecision,
  RecruitmentBudget,
  ReviewQueueItem,
  StandingGrantRecord,
  PolicyVersionSnapshot,
  CareerStrategyCreateRequest,
  CareerStrategyUpdateRequest,
  PolicySimulationRequest,
  PolicySimulationResponse,
  PolicyConflictReport,
  BudgetReservationRequest,
  BudgetReservationResponse,
  BudgetConfirmationRequest,
  BudgetReleaseRequest,
  StandingGrantCreateRequest,
  AutonomyStatusResponse,
  ReviewQueueResolutionRequest,
  PolicyDiagnosticsResponse,
  ConnectorManifest,
  JobSourceConfig,
  JobSourceHealth,
  EmployerCareerSource,
  JobSourceObservation,
  JobSourceSnapshot,
  DiscoveryTaskRecord,
  DiscoverySettingsConfig,
  DiscoveryOverviewStats,
  JobSourceCreateRequest,
  JobSourceUpdateRequest,
  DiscoveryTaskCreateRequest,
  UrlImportRequest,
  ManualImportRequest,
  EmployerCareerPageCreateRequest,
  SourceValidationResult,
  PostingAvailability,
  PrefilterOutcome,
  JobIntelligenceRecord,
  AtomicRequirement,
  StructuredSkill,
  EducationRequirement,
  ExperienceRequirement,
  EmploymentConditions,
  CompensationIntelligence,
  EligibilityConditions,
  ApplicationInstructions,
  RequirementEvidence,
  ConflictRecord,
  JobIntelligenceReviewItem,
  ReviewStatus,
  JobMatchEvaluation,
  MatchEvaluationRequest,
  RankedOpportunityItem,
  RankingOverview,
  JobComparisonMatrix,
  SimulationRequest,
  SimulationResponse,
  RubricConfig,
  MonitoringProfileData,
  MonitoringProfileCreateRequest,
  MonitoringProfileUpdateRequest,
  JobWatchData,
  JobWatchCreateRequest,
  JobWatchUpdateRequest,
  MonitoringRunData,
  JobChangeEventData,
  OpportunityQueueEntryData,
  OpportunityQueueUpdateRequest,
  AlertRuleData,
  AlertRuleCreateRequest,
  AlertRuleUpdateRequest,
  AlertEventData,
  NotificationOutboxData,
  MonitoringSettingsData,
  MonitoringSettingsUpdateRequest,
  MonitoringOverviewKPIs,
  MonitoringMetricsData,
  ComponentHealthData,
  DiagnosticsReport,
  SchedulePreviewResponse,
  AggregationDiagnosticsReport,
  AggregationOverviewStats,
  AggregationSettingsConfig,
  AggregationTaskRecord,
  CanonicalEmployerRecord,
  CanonicalJobConflictRecord,
  CanonicalJobRecord,
  CanonicalJobSourceLinkRecord,
  DuplicateAction,
  DuplicateCandidateRecord,
  MergeExecuteResponse,
  MergePreviewResponse,
  SplitExecuteResponse,
  SplitPreviewResponse,
  IntentResponse,
  IntentCreateRequest,
  ApplicationPreflightReport,
  DossierResponse,
  ReadinessEvaluationResponse,
  WorkflowPlanResponse,
  ApprovalRequirementResponse,
  ApprovalDecisionRequest,
  PreparationTaskResponse,
  PreparationCheckpointResponse,
  PreparationOverviewStats,
  PreparationSettingsConfig,
  PortalAdapterDescriptor,
  FormInspectRequest,
  FormInspectionSummary,
  FormOverviewStats,
  FormSnapshotData,
  FormFieldItem,
  FormFieldMappingItem,
  FormMissingInfoItem,
  FormSensitiveQuestionItem,
  FormMappingConflictItem,
  FormReadinessReportData,
  FormReviewQueueItem,
  FormIntelligenceSettingsData,
  CompletionOverviewStats,
  CompletionSessionCreatePayload,
  CompletionSessionItem,
  CompletionFieldActionItem,
  DocumentAttachmentRecordItem,
  SideEffectLedgerItem,
  CompletionValidationErrorItem,
  CompletionCheckpointItem,
  CompletionReviewItem,
  PreSubmissionReportData,
  Stage34HandoffContractData,
  CompletionSettingsData,
  SubmissionOverviewStats,
  SubmissionIntentItem,
  SubmissionIntentCreatePayload,
  SubmissionPreflightReportData,
  SubmissionAuthorizationStatusData,
  SubmissionApprovalItem,
  SubmissionAttemptItem,
  SubmissionReceiptItem,
  ReconciliationCaseItem,
  DuplicateCheckItem,
  SubmissionBudgetSnapshotData,
  SubmissionSettingsData,
  TrackingAnalyticsOverviewData,
  TrackingAttentionItem,
  TrackingDetailData,
  TrackingDuplicateItem,
  TrackingFollowUpItem,
  TrackingListResponseData,
  TrackingRecordItem,
  TrackingSettingsData,
} from '@autonom/shared-types';
import type {
  DashboardActivityEvent,
  DashboardOverviewResponse,
  DashboardTaskTrendsResponse,
  TaskHistoryEvent,
} from '@/types/dashboard';
import type {
  ApplicationItem,
  ApplicationListResponse,
  ArtifactItem,
  ArtifactListResponse,
  JobListingItem,
  JobListResponse,
} from '@/types/modules';

export interface ApiClientConfig {
  baseUrl: string;
  timeoutMs: number;
}

export interface BackendHealth {
  status: string;
  version: string;
  uptime_seconds: number;
  environment: string;
  is_loopback: boolean;
  timestamp: string;
}

export interface BackendVersion {
  app_name: string;
  version: string;
  api_version: string;
  python_version: string;
  platform: string;
}

export interface BackendReadiness {
  ready: boolean;
  status: string;
  checks: Record<string, boolean>;
  timestamp: string;
}

export class ApiError extends Error {
  constructor(
    message: string,
    public statusCode?: number,
    public details?: unknown
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

const DEFAULT_CONFIG: ApiClientConfig = {
  baseUrl: import.meta.env.VITE_API_URL || 'http://127.0.0.1:8765',
  timeoutMs: 5000,
};

export class ApiClient {
  private config: ApiClientConfig;

  constructor(config: Partial<ApiClientConfig> = {}) {
    this.config = { ...DEFAULT_CONFIG, ...config };
  }

  get baseUrl(): string {
    return this.config.baseUrl;
  }

  private async request<T>(endpoint: string, options: RequestInit = {}): Promise<T> {
    const url = `${this.config.baseUrl}${endpoint}`;
    const controller = new AbortController();
    const timeoutId = setTimeout(() => controller.abort(), this.config.timeoutMs);

    try {
      const response = await fetch(url, {
        ...options,
        signal: controller.signal,
        headers: {
          'Content-Type': 'application/json',
          Authorization: 'Bearer dev-local-autonom-key',
          ...options.headers,
        },
      });

      if (!response.ok) {
        let errorData: unknown;
        try {
          errorData = await response.json();
        } catch {
          errorData = await response.text();
        }
        throw new ApiError(`HTTP Error ${response.status}`, response.status, errorData);
      }

      return (await response.json()) as T;
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        throw err;
      }
      if (err instanceof Error && err.name === 'AbortError') {
        throw new ApiError(`Request timeout after ${this.config.timeoutMs}ms`, 408);
      }
      throw new ApiError(
        err instanceof Error ? err.message : 'Failed to connect to backend service',
        0
      );
    } finally {
      clearTimeout(timeoutId);
    }
  }

  // System & Health Endpoints
  async getHealth(): Promise<BackendHealth> {
    return this.request<BackendHealth>('/api/v1/health');
  }

  async getVersion(): Promise<BackendVersion> {
    return this.request<BackendVersion>('/api/v1/version');
  }

  async getReadiness(): Promise<BackendReadiness> {
    return this.request<BackendReadiness>('/api/v1/ready');
  }

  async getSystemStatus(): Promise<SystemStatusResponse> {
    return this.request<SystemStatusResponse>('/api/v1/system/status');
  }

  async getSystemCapabilities(): Promise<SystemCapabilitiesResponse> {
    return this.request<SystemCapabilitiesResponse>('/api/v1/system/capabilities');
  }

  // Worker Management
  async getWorkers(): Promise<WorkerListResponse> {
    return this.request<WorkerListResponse>('/api/v1/workers');
  }

  // Task Execution Endpoints
  async listTasks(): Promise<TaskListResponse> {
    return this.request<TaskListResponse>('/api/v1/tasks');
  }

  async createTask(request: TaskCreateRequest): Promise<TaskResponse> {
    return this.request<TaskResponse>('/api/v1/tasks', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async getTask(taskId: string): Promise<TaskResponse> {
    return this.request<TaskResponse>(`/api/v1/tasks/${taskId}`);
  }

  async getTaskResult(taskId: string): Promise<TaskResultResponse> {
    return this.request<TaskResultResponse>(`/api/v1/tasks/${taskId}/result`);
  }

  async cancelTask(taskId: string): Promise<TaskCancelResponse> {
    return this.request<TaskCancelResponse>(`/api/v1/tasks/${taskId}/cancel`, {
      method: 'POST',
    });
  }

  // Event System
  async getRecentEvents(limit: number = 50): Promise<EventEnvelope[]> {
    return this.request<EventEnvelope[]>(`/api/v1/events/recent?limit=${limit}`);
  }

  getEventStreamUrl(): string {
    return `${this.config.baseUrl}/api/v1/events/stream`;
  }

  // Storage & Database Diagnostics
  async getStorageStatus(): Promise<StorageStatus> {
    return this.request<StorageStatus>('/api/v1/storage/status');
  }

  async getStorageHealth(): Promise<StorageHealth> {
    return this.request<StorageHealth>('/api/v1/storage/health');
  }

  async listBackups(): Promise<BackupManifest[]> {
    return this.request<BackupManifest[]>('/api/v1/storage/backups');
  }

  async createBackup(): Promise<BackupManifest> {
    return this.request<BackupManifest>('/api/v1/storage/backups', {
      method: 'POST',
    });
  }

  async restoreBackup(filename: string): Promise<RestoreResponse> {
    return this.request<RestoreResponse>('/api/v1/storage/restore', {
      method: 'POST',
      body: JSON.stringify({ filename, confirm: true }),
    });
  }

  // Profiles & Credentials
  async listProfiles(): Promise<ProfileSummary[]> {
    return this.request<ProfileSummary[]>('/api/v1/profiles');
  }

  async getCredentialStatus(): Promise<CredentialStatus[]> {
    return this.request<CredentialStatus[]>('/api/v1/integrations/credentials/status');
  }

  // Dashboard Aggregates (Stage 08)
  async getDashboardOverview(): Promise<DashboardOverviewResponse> {
    return this.request<DashboardOverviewResponse>('/api/v1/dashboard/overview');
  }

  async getDashboardTaskTrends(
    window: 'today' | '7d' | '30d' = '7d'
  ): Promise<DashboardTaskTrendsResponse> {
    return this.request<DashboardTaskTrendsResponse>(
      `/api/v1/dashboard/task-trends?window=${window}`
    );
  }

  async getDashboardActivity(limit: number = 50): Promise<DashboardActivityEvent[]> {
    return this.request<DashboardActivityEvent[]>(`/api/v1/dashboard/activity?limit=${limit}`);
  }

  async getTaskHistory(taskId: string): Promise<TaskHistoryEvent[]> {
    return this.request<TaskHistoryEvent[]>(`/api/v1/tasks/${taskId}/history`);
  }

  // Jobs & Applications (Stage 09 Module Endpoints)
  async listJobs(
    params: {
      status?: string;
      company?: string;
      limit?: number;
      offset?: number;
    } = {}
  ): Promise<JobListResponse> {
    const query = new URLSearchParams();
    if (params.status) query.set('status', params.status);
    if (params.company) query.set('company', params.company);
    if (params.limit) query.set('limit', String(params.limit));
    if (params.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return this.request<JobListResponse>(`/api/v1/jobs${qs ? `?${qs}` : ''}`);
  }

  async getJob(jobId: string): Promise<JobListingItem> {
    return this.request<JobListingItem>(`/api/v1/jobs/${jobId}`);
  }

  async listApplications(
    params: {
      status?: string;
      profileId?: string;
      limit?: number;
      offset?: number;
    } = {}
  ): Promise<ApplicationListResponse> {
    const query = new URLSearchParams();
    if (params.status) query.set('status', params.status);
    if (params.profileId) query.set('profile_id', params.profileId);
    if (params.limit) query.set('limit', String(params.limit));
    if (params.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return this.request<ApplicationListResponse>(`/api/v1/applications${qs ? `?${qs}` : ''}`);
  }

  async getApplication(applicationId: string): Promise<ApplicationItem> {
    return this.request<ApplicationItem>(`/api/v1/applications/${applicationId}`);
  }

  async listArtifacts(
    params: {
      artifactType?: string;
      limit?: number;
      offset?: number;
    } = {}
  ): Promise<ArtifactListResponse> {
    const query = new URLSearchParams();
    if (params.artifactType) query.set('artifact_type', params.artifactType);
    if (params.limit) query.set('limit', String(params.limit));
    if (params.offset) query.set('offset', String(params.offset));
    const qs = query.toString();
    return this.request<ArtifactListResponse>(`/api/v1/artifacts${qs ? `?${qs}` : ''}`);
  }

  async getArtifact(artifactId: string): Promise<ArtifactItem> {
    return this.request<ArtifactItem>(`/api/v1/artifacts/${artifactId}`);
  }

  // Centralized Settings (Stage 10)
  async getAllSettings(): Promise<AllSettingsResponse> {
    return this.request<AllSettingsResponse>('/api/v1/settings/all');
  }

  async getSettingCategory<T>(category: string): Promise<T> {
    const res = await this.request<{ category: string; value: T }>(`/api/v1/settings/${category}`);
    return res.value;
  }

  async updateSettingCategory<T>(category: string, value: Partial<T>): Promise<T> {
    const res = await this.request<{ category: string; value: T }>(`/api/v1/settings/${category}`, {
      method: 'PATCH',
      body: JSON.stringify(value),
    });
    return res.value;
  }

  async resetSettingCategory<T>(category: string): Promise<T> {
    const res = await this.request<{ reset: boolean; category: string; defaults: T }>(
      `/api/v1/settings/${category}/reset`,
      { method: 'POST' }
    );
    return res.defaults;
  }

  async exportSettings(): Promise<SettingsExportPayload> {
    return this.request<SettingsExportPayload>('/api/v1/settings/export');
  }

  async importSettings(
    payload: SettingsImportPayload
  ): Promise<{ success: boolean; imported_categories: string[]; total_categories: number }> {
    return this.request<{
      success: boolean;
      imported_categories: string[];
      total_categories: number;
    }>('/api/v1/settings/import', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async getSettingsSchema(): Promise<SettingsSchemaMetadataResponse> {
    return this.request<SettingsSchemaMetadataResponse>('/api/v1/settings/schema');
  }

  async getIntegrationConfigurations(): Promise<IntegrationConfigurationResponse> {
    return this.request<IntegrationConfigurationResponse>('/api/v1/integrations/configurations');
  }

  async storeCredential(
    provider: string,
    secretValue: string,
    credentialType: string = 'api_key'
  ): Promise<unknown> {
    return this.request('/api/v1/integrations/credentials', {
      method: 'POST',
      body: JSON.stringify({
        provider,
        secret_value: secretValue,
        credential_type: credentialType,
      }),
    });
  }

  async deleteCredential(provider: string): Promise<unknown> {
    return this.request(`/api/v1/integrations/credentials/${provider}`, {
      method: 'DELETE',
    });
  }

  // =========================================================================
  // AI Model Gateway Endpoints (Stage 11)
  // =========================================================================

  async getAIProviders(): Promise<ProviderSummary[]> {
    return this.request<ProviderSummary[]>('/api/v1/ai/providers');
  }

  async getAIProviderHealth(providerId: string): Promise<ProviderHealth> {
    return this.request<ProviderHealth>(`/api/v1/ai/providers/${providerId}/health`);
  }

  async getAIModels(providerId?: string): Promise<ModelInfo[]> {
    const query = providerId ? `?provider_id=${encodeURIComponent(providerId)}` : '';
    return this.request<ModelInfo[]>(`/api/v1/ai/models${query}`);
  }

  async getAIModel(providerId: string, modelId: string): Promise<ModelInfo> {
    return this.request<ModelInfo>(`/api/v1/ai/models/${providerId}/${modelId}`);
  }

  async refreshAIModels(): Promise<ModelInfo[]> {
    return this.request<ModelInfo[]>('/api/v1/ai/models/refresh', {
      method: 'POST',
    });
  }

  async loadLocalAIModel(
    modelId: string
  ): Promise<{ status: string; model_id: string; currently_loaded: string | null }> {
    return this.request('/api/v1/ai/models/local/load', {
      method: 'POST',
      body: JSON.stringify({ model_id: modelId }),
    });
  }

  async unloadLocalAIModel(modelId: string): Promise<{ status: string; model_id: string }> {
    return this.request('/api/v1/ai/models/local/unload', {
      method: 'POST',
      body: JSON.stringify({ model_id: modelId }),
    });
  }

  async createInferenceRequest(request: InferenceRequest): Promise<InferenceResponse> {
    return this.request<InferenceResponse>('/api/v1/ai/requests', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async previewAIRoute(request: InferenceRequest): Promise<RoutingDecision> {
    return this.request<RoutingDecision>('/api/v1/ai/route/preview', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async cancelAIRequest(requestId: string): Promise<{ request_id: string; cancelled: boolean }> {
    return this.request(`/api/v1/ai/requests/${requestId}/cancel`, {
      method: 'POST',
    });
  }

  async getAIHardwareResources(): Promise<HardwareTelemetry> {
    return this.request<HardwareTelemetry>('/api/v1/ai/resources');
  }

  async getAIUsageSummary(days: number = 30): Promise<AIUsageSummary> {
    return this.request<AIUsageSummary>(`/api/v1/ai/usage?days=${days}`);
  }

  async listInferenceRequests(params?: {
    limit?: number;
    offset?: number;
    provider_id?: string;
    status?: string;
    category?: string;
  }): Promise<{ items: any[]; total: number }> {
    const q = new URLSearchParams();
    if (params?.limit) q.set('limit', String(params.limit));
    if (params?.offset) q.set('offset', String(params.offset));
    if (params?.provider_id) q.set('provider_id', params.provider_id);
    if (params?.status) q.set('status', params.status);
    if (params?.category) q.set('category', params.category);
    return this.request(`/api/v1/ai/requests?${q.toString()}`);
  }

  async getAIRoutingPreferences(): Promise<AIRoutingPreference[]> {
    return this.request<AIRoutingPreference[]>('/api/v1/ai/routing/preferences');
  }

  async updateAIRoutingPreference(preference: {
    category: TaskCategory;
    preferred_provider: string;
    preferred_model: string;
    fallback_provider?: string | null;
    fallback_model?: string | null;
    is_local_only?: boolean;
  }): Promise<any> {
    return this.request('/api/v1/ai/routing/preferences', {
      method: 'PATCH',
      body: JSON.stringify(preference),
    });
  }

  streamAIChat(
    payload: {
      prompt: string;
      system_prompt?: string | null;
      task_category?: TaskCategory;
      routing_strategy?: string;
      provider_preference?: string | null;
      model_preference?: string | null;
      temperature?: number;
      max_tokens?: number;
      is_local_only?: boolean;
    },
    callbacks: {
      onStart?: (data: any) => void;
      onDelta: (delta: string) => void;
      onComplete: (data: any) => void;
      onError: (err: string) => void;
    }
  ): () => void {
    const controller = new AbortController();
    const token = 'dev-local-autonom-key';

    (async () => {
      try {
        const response = await fetch(`${this.baseUrl}/api/v1/ai/chat/stream`, {
          method: 'POST',
          headers: {
            'Content-Type': 'application/json',
            Authorization: `Bearer ${token}`,
          },
          body: JSON.stringify(payload),
          signal: controller.signal,
        });

        if (!response.ok) {
          const errText = await response.text();
          callbacks.onError(`HTTP ${response.status}: ${errText}`);
          return;
        }

        const reader = response.body?.getReader();
        if (!reader) {
          callbacks.onError('ReadableStream not supported by browser.');
          return;
        }

        const decoder = new TextDecoder();
        let buffer = '';

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;

          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';

          let currentEvent = 'message';
          for (const line of lines) {
            if (line.startsWith('event: ')) {
              currentEvent = line.slice(7).trim();
            } else if (line.startsWith('data: ')) {
              const dataStr = line.slice(6).trim();
              try {
                const data = JSON.parse(dataStr);
                if (currentEvent === 'start') {
                  callbacks.onStart?.(data);
                } else if (currentEvent === 'delta') {
                  callbacks.onDelta(data.delta || '');
                } else if (currentEvent === 'complete') {
                  callbacks.onComplete(data);
                } else if (currentEvent === 'error') {
                  callbacks.onError(data.error || 'Stream error');
                } else if (currentEvent === 'cancelled') {
                  callbacks.onError('Generation cancelled.');
                }
              } catch {
                // Ignore parse errors on partial chunks
              }
            }
          }
        }
      } catch (err: any) {
        if (err.name !== 'AbortError') {
          callbacks.onError(err.message || 'Stream connection error');
        }
      }
    })();

    return () => {
      controller.abort();
    };
  }

  // ==========================================
  // Multi-Agent Orchestration Methods (Stage 12)
  // ==========================================

  async createWorkflow(request: WorkflowCreateRequest): Promise<WorkflowResponse> {
    return this.request<WorkflowResponse>('/api/v1/orchestration/workflows', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async listWorkflows(status?: WorkflowStatus, limit = 50, offset = 0): Promise<WorkflowSummary[]> {
    const params = new URLSearchParams();
    if (status) params.append('status', status);
    params.append('limit', limit.toString());
    params.append('offset', offset.toString());
    return this.request<WorkflowSummary[]>(`/api/v1/orchestration/workflows?${params.toString()}`);
  }

  async getWorkflow(workflowId: string): Promise<WorkflowResponse> {
    return this.request<WorkflowResponse>(`/api/v1/orchestration/workflows/${encodeURIComponent(workflowId)}`);
  }

  async startWorkflow(workflowId: string, background = true): Promise<WorkflowResponse> {
    return this.request<WorkflowResponse>(
      `/api/v1/orchestration/workflows/${encodeURIComponent(workflowId)}/start?background=${background}`,
      { method: 'POST' }
    );
  }

  async pauseWorkflow(workflowId: string): Promise<WorkflowResponse> {
    return this.request<WorkflowResponse>(
      `/api/v1/orchestration/workflows/${encodeURIComponent(workflowId)}/pause`,
      { method: 'POST' }
    );
  }

  async resumeWorkflow(workflowId: string): Promise<WorkflowResponse> {
    return this.request<WorkflowResponse>(
      `/api/v1/orchestration/workflows/${encodeURIComponent(workflowId)}/resume`,
      { method: 'POST' }
    );
  }

  async cancelWorkflow(workflowId: string): Promise<WorkflowResponse> {
    return this.request<WorkflowResponse>(
      `/api/v1/orchestration/workflows/${encodeURIComponent(workflowId)}/cancel`,
      { method: 'POST' }
    );
  }

  async replanWorkflow(workflowId: string, request: WorkflowReplanRequest): Promise<WorkflowResponse> {
    return this.request<WorkflowResponse>(
      `/api/v1/orchestration/workflows/${encodeURIComponent(workflowId)}/replan`,
      {
        method: 'POST',
        body: JSON.stringify(request),
      }
    );
  }

  async getWorkflowDag(workflowId: string): Promise<DAGVisualizationData> {
    return this.request<DAGVisualizationData>(
      `/api/v1/orchestration/workflows/${encodeURIComponent(workflowId)}/dag`
    );
  }

  async getWorkflowExecutions(workflowId: string): Promise<any[]> {
    return this.request<any[]>(`/api/v1/orchestration/workflows/${encodeURIComponent(workflowId)}/executions`);
  }

  async getWorkflowMessages(workflowId: string): Promise<any[]> {
    return this.request<any[]>(`/api/v1/orchestration/workflows/${encodeURIComponent(workflowId)}/messages`);
  }

  async getWorkflowVerifications(workflowId: string): Promise<any[]> {
    return this.request<any[]>(`/api/v1/orchestration/workflows/${encodeURIComponent(workflowId)}/verifications`);
  }

  async getWorkflowRecoveries(workflowId: string): Promise<any[]> {
    return this.request<any[]>(`/api/v1/orchestration/workflows/${encodeURIComponent(workflowId)}/recoveries`);
  }

  async listAgents(onlyAvailable = false): Promise<AgentDefinition[]> {
    return this.request<AgentDefinition[]>(
      `/api/v1/orchestration/agents?only_available=${onlyAvailable}`
    );
  }

  async listCapabilities(): Promise<CapabilityDefinition[]> {
    return this.request<CapabilityDefinition[]>('/api/v1/orchestration/capabilities');
  }

  async getOrchestrationStats(): Promise<OrchestrationStats> {
    return this.request<OrchestrationStats>('/api/v1/orchestration/stats');
  }

  // ==========================================
  // Specialist Agent Methods (Stage 13)
  // ==========================================

  async listAgentManifests(params?: {
    category?: string;
    status?: string;
    onlyAvailable?: boolean;
  }): Promise<AgentManifest[]> {
    const searchParams = new URLSearchParams();
    if (params?.category) searchParams.append('category', params.category);
    if (params?.status) searchParams.append('status', params.status);
    if (params?.onlyAvailable) searchParams.append('only_available', 'true');
    const query = searchParams.toString() ? `?${searchParams.toString()}` : '';
    return this.request<AgentManifest[]>(`/api/v1/agents${query}`);
  }

  async getAgentManifest(agentId: string): Promise<AgentManifest> {
    return this.request<AgentManifest>(`/api/v1/agents/${encodeURIComponent(agentId)}`);
  }

  async getAgentCapabilities(agentId: string): Promise<CapabilityDefinition[]> {
    return this.request<CapabilityDefinition[]>(`/api/v1/agents/${encodeURIComponent(agentId)}/capabilities`);
  }

  async getAgentStatus(agentId: string): Promise<AgentStatusResponse> {
    return this.request<AgentStatusResponse>(`/api/v1/agents/${encodeURIComponent(agentId)}/status`);
  }

  async getAgentExecutions(agentId: string, limit = 50): Promise<AgentExecutionHistoryItem[]> {
    return this.request<AgentExecutionHistoryItem[]>(
      `/api/v1/agents/${encodeURIComponent(agentId)}/executions?limit=${limit}`
    );
  }

  async getAgentConfiguration(agentId: string): Promise<any> {
    return this.request<any>(`/api/v1/agents/${encodeURIComponent(agentId)}/configuration`);
  }

  async updateAgentConfiguration(
    agentId: string,
    patch: AgentConfigurationUpdate
  ): Promise<AgentManifest> {
    return this.request<AgentManifest>(`/api/v1/agents/${encodeURIComponent(agentId)}/configuration`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    });
  }

  async testAgent(agentId: string): Promise<{ passed: boolean; details: string; duration_ms: number; tested_at: string }> {
    return this.request<{ passed: boolean; details: string; duration_ms: number; tested_at: string }>(
      `/api/v1/agents/${encodeURIComponent(agentId)}/test`,
      { method: 'POST' }
    );
  }

  async listAllCapabilities(): Promise<CapabilityDefinition[]> {
    return this.request<CapabilityDefinition[]>('/api/v1/agents/capabilities');
  }

  // --- Stage 14: Security, Authorization, Grants & Emergency Stop ---

  async getPermissionsTaxonomy(): Promise<{
    categories: PermissionCategory[];
    risk_levels: RiskLevel[];
    action_effects: string[];
    approval_modes: ApprovalMode[];
    grant_types: GrantType[];
  }> {
    return this.request('/api/v1/security/permissions');
  }

  async getEmergencyStopStatus(): Promise<EmergencyStopState> {
    return this.request<EmergencyStopState>('/api/v1/security/emergency-stop');
  }

  async activateEmergencyStop(reason?: string): Promise<EmergencyStopState> {
    return this.request<EmergencyStopState>('/api/v1/security/emergency-stop', {
      method: 'POST',
      body: JSON.stringify({ reason }),
    });
  }

  async clearEmergencyStop(): Promise<EmergencyStopState> {
    return this.request<EmergencyStopState>('/api/v1/security/emergency-stop/clear', {
      method: 'POST',
    });
  }

  async pauseAutomation(reason?: string): Promise<EmergencyStopState> {
    return this.request<EmergencyStopState>('/api/v1/security/automation/pause', {
      method: 'POST',
      body: JSON.stringify({ reason }),
    });
  }

  async resumeAutomation(): Promise<EmergencyStopState> {
    return this.request<EmergencyStopState>('/api/v1/security/automation/resume', {
      method: 'POST',
    });
  }

  async listPolicies(enabledOnly = false): Promise<AuthorizationPolicy[]> {
    return this.request<AuthorizationPolicy[]>(
      `/api/v1/security/policies${enabledOnly ? '?enabled_only=true' : ''}`
    );
  }

  async getPolicy(id: string): Promise<AuthorizationPolicy> {
    return this.request<AuthorizationPolicy>(`/api/v1/security/policies/${encodeURIComponent(id)}`);
  }

  async createPolicy(policy: Partial<AuthorizationPolicy>): Promise<AuthorizationPolicy> {
    return this.request<AuthorizationPolicy>('/api/v1/security/policies', {
      method: 'POST',
      body: JSON.stringify(policy),
    });
  }

  async updatePolicy(
    id: string,
    patch: Partial<AuthorizationPolicy> & { expected_version?: number; change_reason?: string }
  ): Promise<AuthorizationPolicy> {
    return this.request<AuthorizationPolicy>(`/api/v1/security/policies/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(patch),
    });
  }

  async revokePolicy(id: string): Promise<AuthorizationPolicy> {
    return this.request<AuthorizationPolicy>(`/api/v1/security/policies/${encodeURIComponent(id)}/revoke`, {
      method: 'POST',
    });
  }

  async evaluatePolicyPreview(request: any): Promise<AuthorizationDecision> {
    return this.request<AuthorizationDecision>('/api/v1/security/policies/evaluate', {
      method: 'POST',
      body: JSON.stringify(request),
    });
  }

  async listGrants(params?: {
    activeOnly?: boolean;
    subjectId?: string;
    workflowId?: string;
  }): Promise<AuthorizationGrant[]> {
    const searchParams = new URLSearchParams();
    if (params?.activeOnly) searchParams.append('active_only', 'true');
    if (params?.subjectId) searchParams.append('subject_id', params.subjectId);
    if (params?.workflowId) searchParams.append('workflow_id', params.workflowId);
    const query = searchParams.toString() ? `?${searchParams.toString()}` : '';
    return this.request<AuthorizationGrant[]>(`/api/v1/security/grants${query}`);
  }

  async createGrant(grant: any): Promise<AuthorizationGrant> {
    return this.request<AuthorizationGrant>('/api/v1/security/grants', {
      method: 'POST',
      body: JSON.stringify(grant),
    });
  }

  async revokeGrant(id: string, reason?: string): Promise<AuthorizationGrant> {
    const query = reason ? `?reason=${encodeURIComponent(reason)}` : '';
    return this.request<AuthorizationGrant>(`/api/v1/security/grants/${encodeURIComponent(id)}/revoke${query}`, {
      method: 'POST',
    });
  }

  async listApprovals(params?: {
    status?: string;
    workflowId?: string;
    agentId?: string;
    limit?: number;
    offset?: number;
  }): Promise<ApprovalRequest[]> {
    const searchParams = new URLSearchParams();
    if (params?.status) searchParams.append('status', params.status);
    if (params?.workflowId) searchParams.append('workflow_id', params.workflowId);
    if (params?.agentId) searchParams.append('agent_id', params.agentId);
    if (params?.limit) searchParams.append('limit', String(params.limit));
    if (params?.offset) searchParams.append('offset', String(params.offset));
    const query = searchParams.toString() ? `?${searchParams.toString()}` : '';
    return this.request<ApprovalRequest[]>(`/api/v1/security/approvals${query}`);
  }

  async getApproval(id: string): Promise<ApprovalRequest> {
    return this.request<ApprovalRequest>(`/api/v1/security/approvals/${encodeURIComponent(id)}`);
  }

  async approveRequest(
    id: string,
    options?: {
      reason?: string;
      approval_mode?: ApprovalMode;
      valid_until_seconds?: number;
    }
  ): Promise<ApprovalRequest> {
    return this.request<ApprovalRequest>(`/api/v1/security/approvals/${encodeURIComponent(id)}/approve`, {
      method: 'POST',
      body: JSON.stringify({
        decision: 'approve',
        reason: options?.reason,
        approval_mode: options?.approval_mode || 'one_time',
        valid_until_seconds: options?.valid_until_seconds,
      }),
    });
  }

  async denyRequest(id: string, options?: { reason?: string }): Promise<ApprovalRequest> {
    return this.request<ApprovalRequest>(`/api/v1/security/approvals/${encodeURIComponent(id)}/deny`, {
      method: 'POST',
      body: JSON.stringify({
        decision: 'deny',
        reason: options?.reason,
      }),
    });
  }

  async listSecurityAuditLogs(params?: {
    limit?: number;
    offset?: number;
    correlationId?: string;
    outcome?: string;
    agentId?: string;
  }): Promise<SecurityAuditEntry[]> {
    const searchParams = new URLSearchParams();
    if (params?.limit) searchParams.append('limit', String(params.limit));
    if (params?.offset) searchParams.append('offset', String(params.offset));
    if (params?.correlationId) searchParams.append('correlation_id', params.correlationId);
    if (params?.outcome) searchParams.append('outcome', params.outcome);
    if (params?.agentId) searchParams.append('agent_id', params.agentId);
    const query = searchParams.toString() ? `?${searchParams.toString()}` : '';
    return this.request<SecurityAuditEntry[]>(`/api/v1/security/audit${query}`);
  }

  // -------------------------------------------------------------------------
  // Stage 15: Agent Memory & Hybrid Retrieval Engine
  // -------------------------------------------------------------------------

  async getMemoryStatus(): Promise<MemoryStatsResponse> {
    return this.request<MemoryStatsResponse>('/api/v1/memory/status');
  }

  async listMemories(params?: {
    owner_scope?: MemoryScope;
    scope_id?: string;
    memory_type?: MemoryType;
    limit?: number;
    offset?: number;
  }): Promise<MemoryRecord[]> {
    const searchParams = new URLSearchParams();
    if (params?.owner_scope) searchParams.append('owner_scope', params.owner_scope);
    if (params?.scope_id) searchParams.append('scope_id', params.scope_id);
    if (params?.memory_type) searchParams.append('memory_type', params.memory_type);
    if (params?.limit) searchParams.append('limit', String(params.limit));
    if (params?.offset) searchParams.append('offset', String(params.offset));
    const query = searchParams.toString() ? `?${searchParams.toString()}` : '';
    return this.request<MemoryRecord[]>(`/api/v1/memory${query}`);
  }

  async getMemory(id: string): Promise<MemoryRecord> {
    return this.request<MemoryRecord>(`/api/v1/memory/${encodeURIComponent(id)}`);
  }

  async createMemory(payload: {
    memory_type?: MemoryType;
    title: string;
    content: string;
    summary?: string;
    owner_scope?: MemoryScope;
    scope_id: string;
    source_type?: string;
    source_ref?: string;
    verification_status?: string;
    confidence_category?: string;
    sensitivity_category?: string;
  }): Promise<MemoryRecord> {
    return this.request<MemoryRecord>('/api/v1/memory', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async updateMemory(
    id: string,
    payload: {
      title?: string;
      content?: string;
      summary?: string;
      verification_status?: string;
      confidence_category?: string;
      sensitivity_category?: string;
      superseded_by?: string;
    }
  ): Promise<MemoryRecord> {
    return this.request<MemoryRecord>(`/api/v1/memory/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  async deleteMemory(id: string): Promise<void> {
    await this.request<void>(`/api/v1/memory/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
  }

  async searchMemory(payload: {
    query: string;
    search_mode?: SearchMode;
    memory_types?: MemoryType[];
    owner_scope?: MemoryScope;
    scope_id?: string;
    limit?: number;
    min_score?: number;
    exclude_superseded?: boolean;
  }): Promise<MemorySearchResponse> {
    const mode = payload.search_mode || 'hybrid';
    const path =
      mode === 'semantic'
        ? '/api/v1/memory/search/semantic'
        : mode === 'keyword'
          ? '/api/v1/memory/search/keyword'
          : '/api/v1/memory/search';
    return this.request<MemorySearchResponse>(path, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async listMemoryConflicts(status: string = 'unresolved'): Promise<MemoryConflict[]> {
    return this.request<MemoryConflict[]>(`/api/v1/memory/conflicts?status=${encodeURIComponent(status)}`);
  }

  async resolveMemoryConflict(
    conflictId: string,
    payload: { resolution_action: string; superseding_memory_id?: string }
  ): Promise<MemoryConflict> {
    return this.request<MemoryConflict>(
      `/api/v1/memory/conflicts/${encodeURIComponent(conflictId)}/resolve`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    );
  }

  async listProceduralMemories(capabilityId?: string): Promise<ProceduralMemory[]> {
    const query = capabilityId ? `?capability_id=${encodeURIComponent(capabilityId)}` : '';
    return this.request<ProceduralMemory[]>(`/api/v1/memory/procedures${query}`);
  }

  async rebuildMemoryIndex(): Promise<{ status: string; vector_store_size: number }> {
    return this.request<{ status: string; vector_store_size: number }>('/api/v1/memory/index/rebuild', {
      method: 'POST',
    });
  }

  async consolidateMemories(scopeId: string): Promise<{ scope_id: string; consolidated_records: number }> {
    return this.request<{ scope_id: string; consolidated_records: number }>(
      `/api/v1/memory/consolidate?scope_id=${encodeURIComponent(scopeId)}`,
      {
        method: 'POST',
      }
    );
  }

  // -------------------------------------------------------------------------
  // Stage 16 Browser Automation Methods
  // -------------------------------------------------------------------------

  async getBrowserRuntimeStatus(): Promise<BrowserRuntimeStatus> {
    return this.request<BrowserRuntimeStatus>('/api/v1/browser/status');
  }

  async listBrowserSessions(): Promise<BrowserSessionSummary[]> {
    return this.request<BrowserSessionSummary[]>('/api/v1/browser/sessions');
  }

  async createBrowserSession(req: BrowserSessionCreateRequest = {}): Promise<BrowserSessionResponse> {
    return this.request<BrowserSessionResponse>('/api/v1/browser/sessions', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getBrowserSession(sessionId: string): Promise<BrowserSessionResponse> {
    return this.request<BrowserSessionResponse>(`/api/v1/browser/sessions/${encodeURIComponent(sessionId)}`);
  }

  async closeBrowserSession(sessionId: string): Promise<void> {
    await this.request<void>(`/api/v1/browser/sessions/${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
    });
  }

  async navigateBrowser(sessionId: string, req: BrowserNavigateRequest): Promise<BrowserNavigateResponse> {
    return this.request<BrowserNavigateResponse>(`/api/v1/browser/sessions/${encodeURIComponent(sessionId)}/navigate`, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getBrowserActivePage(sessionId: string): Promise<{ session_id: string; tab_id: string; title: string; url: string; status: string }> {
    return this.request(`/api/v1/browser/sessions/${encodeURIComponent(sessionId)}/page`);
  }

  async inspectBrowserDOM(sessionId: string, req?: DOMInspectionRequest): Promise<DOMInspectionResponse> {
    return this.request<DOMInspectionResponse>(`/api/v1/browser/sessions/${encodeURIComponent(sessionId)}/inspect`, {
      method: 'POST',
      body: JSON.stringify(req || {}),
    });
  }

  async executeBrowserAction(sessionId: string, req: BrowserActionRequest): Promise<BrowserActionResponse> {
    return this.request<BrowserActionResponse>(`/api/v1/browser/sessions/${encodeURIComponent(sessionId)}/actions`, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async executeBatchBrowserActions(sessionId: string, req: BrowserBatchActionsRequest): Promise<BrowserBatchActionsResponse> {
    return this.request<BrowserBatchActionsResponse>(`/api/v1/browser/sessions/${encodeURIComponent(sessionId)}/batch-actions`, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async captureBrowserScreenshot(sessionId: string, req?: BrowserScreenshotRequest): Promise<BrowserScreenshotResponse> {
    return this.request<BrowserScreenshotResponse>(`/api/v1/browser/sessions/${encodeURIComponent(sessionId)}/screenshot`, {
      method: 'POST',
      body: JSON.stringify(req || {}),
    });
  }

  async listBrowserTabs(sessionId: string): Promise<BrowserTabInfo[]> {
    return this.request<BrowserTabInfo[]>(`/api/v1/browser/sessions/${encodeURIComponent(sessionId)}/tabs`);
  }

  async createBrowserTab(sessionId: string, req?: BrowserTabCreateRequest): Promise<BrowserTabInfo> {
    return this.request<BrowserTabInfo>(`/api/v1/browser/sessions/${encodeURIComponent(sessionId)}/tabs`, {
      method: 'POST',
      body: JSON.stringify(req || {}),
    });
  }

  async switchBrowserTab(sessionId: string, tabId: string): Promise<{ session_id: string; active_tab_id: string; success: boolean }> {
    return this.request(`/api/v1/browser/sessions/${encodeURIComponent(sessionId)}/tabs/switch`, {
      method: 'PUT',
      body: JSON.stringify({ tab_id: tabId }),
    });
  }

  async closeBrowserTab(sessionId: string, tabId: string): Promise<void> {
    await this.request<void>(`/api/v1/browser/sessions/${encodeURIComponent(sessionId)}/tabs/${encodeURIComponent(tabId)}`, {
      method: 'DELETE',
    });
  }

  async listBrowserProfiles(): Promise<BrowserProfileResponse[]> {
    return this.request<BrowserProfileResponse[]>('/api/v1/browser/profiles');
  }

  async createBrowserProfile(req: BrowserProfileCreateRequest): Promise<BrowserProfileResponse> {
    return this.request<BrowserProfileResponse>('/api/v1/browser/profiles', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listBrowserDownloads(): Promise<BrowserDownloadResponse[]> {
    return this.request<BrowserDownloadResponse[]>('/api/v1/browser/downloads');
  }

  async listBrowserTasks(): Promise<BrowserTaskResponse[]> {
    return this.request<BrowserTaskResponse[]>('/api/v1/browser/tasks');
  }

  async createBrowserTask(req: BrowserTaskCreateRequest): Promise<BrowserTaskResponse> {
    return this.request<BrowserTaskResponse>('/api/v1/browser/tasks', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  // -------------------------------------------------------------------------
  // Stage 17: Native Windows Structural Automation Methods
  // -------------------------------------------------------------------------

  async getDesktopStatus(): Promise<DesktopDiagnosticsInfo> {
    return this.request<DesktopDiagnosticsInfo>('/api/v1/desktop/status');
  }

  async getDesktopSession(): Promise<DesktopSessionInfo> {
    return this.request<DesktopSessionInfo>('/api/v1/desktop/session');
  }

  async listDesktopApplications(): Promise<DesktopApplicationInfo[]> {
    return this.request<DesktopApplicationInfo[]>('/api/v1/desktop/applications');
  }

  async launchDesktopApplication(executableName: string, args: string[] = []): Promise<WindowInfo | null> {
    return this.request<WindowInfo | null>('/api/v1/desktop/applications/launch', {
      method: 'POST',
      body: JSON.stringify({ executable_name: executableName, arguments: args }),
    });
  }

  async listDesktopWindows(includeInvisible = false): Promise<WindowInfo[]> {
    return this.request<WindowInfo[]>(`/api/v1/desktop/windows?include_invisible=${includeInvisible}`);
  }

  async getDesktopWindow(windowRef: string): Promise<WindowInfo> {
    return this.request<WindowInfo>(`/api/v1/desktop/windows/${encodeURIComponent(windowRef)}`);
  }

  async manageDesktopWindow(windowRef: string, action: WindowManageAction): Promise<{ window_ref: string; action: string; success: boolean }> {
    return this.request(`/api/v1/desktop/windows/${encodeURIComponent(windowRef)}/manage`, {
      method: 'POST',
      body: JSON.stringify({ action }),
    });
  }

  async inspectDesktopTree(windowRef: string, options?: InspectionOptions): Promise<UITreeSnapshot> {
    return this.request<UITreeSnapshot>(`/api/v1/desktop/windows/${encodeURIComponent(windowRef)}/inspect`, {
      method: 'POST',
      body: JSON.stringify(options || {}),
    });
  }

  async searchDesktopElements(windowRef: string, query: ElementQuery): Promise<UIElementInfo[]> {
    return this.request<UIElementInfo[]>('/api/v1/desktop/elements/search', {
      method: 'POST',
      body: JSON.stringify({ window_ref: windowRef, query }),
    });
  }

  async executeDesktopAction(req: DesktopActionRequest): Promise<DesktopActionResult> {
    return this.request<DesktopActionResult>('/api/v1/desktop/actions', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listDesktopActions(limit = 50): Promise<DesktopActionResult[]> {
    return this.request<DesktopActionResult[]>(`/api/v1/desktop/actions?limit=${limit}`);
  }

  async getDesktopAction(actionId: string): Promise<DesktopActionResult> {
    return this.request<DesktopActionResult>(`/api/v1/desktop/actions/${encodeURIComponent(actionId)}`);
  }

  async listDesktopTasks(): Promise<DesktopTaskResponse[]> {
    return this.request<DesktopTaskResponse[]>('/api/v1/desktop/tasks');
  }

  async submitDesktopTask(req: DesktopTaskRequest): Promise<DesktopTaskResponse> {
    return this.request<DesktopTaskResponse>('/api/v1/desktop/tasks', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getDesktopTask(taskId: string): Promise<DesktopTaskResponse> {
    return this.request<DesktopTaskResponse>(`/api/v1/desktop/tasks/${encodeURIComponent(taskId)}`);
  }

  async cancelDesktopTask(taskId: string): Promise<{ task_id: string; status: string }> {
    return this.request(`/api/v1/desktop/tasks/${encodeURIComponent(taskId)}/cancel`, {
      method: 'POST',
    });
  }

  async getDesktopDiagnostics(): Promise<DesktopDiagnosticsInfo> {
    return this.request<DesktopDiagnosticsInfo>('/api/v1/desktop/diagnostics');
  }

  async getDesktopCapabilities(): Promise<Array<{ name: string; description: string }>> {
    return this.request<Array<{ name: string; description: string }>>('/api/v1/desktop/capabilities');
  }

  // =========================================================================
  // Stage 18: Visual Computer Automation
  // =========================================================================

  async getVisualDiagnostics(): Promise<VisualDiagnosticsInfo> {
    return this.request<VisualDiagnosticsInfo>('/api/v1/visual/diagnostics');
  }

  async listVisualMonitors(): Promise<DisplayInfo[]> {
    return this.request<DisplayInfo[]>('/api/v1/visual/monitors');
  }

  async createVisualSession(req: CaptureSessionCreateRequest): Promise<CaptureSessionResponse> {
    return this.request<CaptureSessionResponse>('/api/v1/visual/sessions', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listVisualSessions(): Promise<CaptureSessionResponse[]> {
    return this.request<CaptureSessionResponse[]>('/api/v1/visual/sessions');
  }

  async getVisualSession(sessionId: string): Promise<CaptureSessionResponse> {
    return this.request<CaptureSessionResponse>(`/api/v1/visual/sessions/${encodeURIComponent(sessionId)}`);
  }

  async closeVisualSession(sessionId: string): Promise<{ session_id: string; closed: boolean }> {
    return this.request<{ session_id: string; closed: boolean }>(`/api/v1/visual/sessions/${encodeURIComponent(sessionId)}`, {
      method: 'DELETE',
    });
  }

  async captureVisualFrame(sessionId: string): Promise<{
    frame_id: string;
    session_id: string;
    metadata: any;
    thumbnail_b64: string;
  }> {
    return this.request(`/api/v1/visual/sessions/${encodeURIComponent(sessionId)}/frame`, {
      method: 'POST',
    });
  }

  async runVisualOCR(sessionId: string): Promise<OCRResult> {
    return this.request<OCRResult>(`/api/v1/visual/sessions/${encodeURIComponent(sessionId)}/ocr`, {
      method: 'POST',
    });
  }

  async findVisualText(sessionId: string, query: string): Promise<OCRLine[]> {
    return this.request<OCRLine[]>(`/api/v1/visual/sessions/${encodeURIComponent(sessionId)}/find-text`, {
      method: 'POST',
      body: JSON.stringify({ query }),
    });
  }

  async detectVisualElements(sessionId: string): Promise<VisualElementDetection[]> {
    return this.request<VisualElementDetection[]>(`/api/v1/visual/sessions/${encodeURIComponent(sessionId)}/detect-elements`, {
      method: 'POST',
    });
  }

  async groundVisualQuery(sessionId: string, query: string): Promise<VisualGroundingResult> {
    return this.request<VisualGroundingResult>(`/api/v1/visual/sessions/${encodeURIComponent(sessionId)}/ground`, {
      method: 'POST',
      body: JSON.stringify({ query }),
    });
  }

  async executeVisualAction(sessionId: string, action: VisualActionRequest): Promise<VisualActionResult> {
    return this.request<VisualActionResult>(`/api/v1/visual/sessions/${encodeURIComponent(sessionId)}/actions`, {
      method: 'POST',
      body: JSON.stringify(action),
    });
  }

  async quickVisualClick(
    sessionId: string,
    x: number,
    y: number,
    button: string = 'left',
    clicks: number = 1,
  ): Promise<VisualActionResult> {
    return this.request<VisualActionResult>('/api/v1/visual/quick-click', {
      method: 'POST',
      body: JSON.stringify({ session_id: sessionId, x, y, button, clicks }),
    });
  }

  async quickVisualType(
    sessionId: string,
    text: string,
    targetElement?: string,
  ): Promise<VisualActionResult> {
    return this.request<VisualActionResult>('/api/v1/visual/quick-type', {
      method: 'POST',
      body: JSON.stringify({ session_id: sessionId, text, target_element: targetElement }),
    });
  }

  async submitVisualTask(req: VisualTaskRequest): Promise<VisualTaskResponse> {
    return this.request<VisualTaskResponse>('/api/v1/visual/tasks', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listVisualTasks(): Promise<VisualTaskResponse[]> {
    return this.request<VisualTaskResponse[]>('/api/v1/visual/tasks');
  }

  async getVisualTask(taskId: string): Promise<VisualTaskResponse> {
    return this.request<VisualTaskResponse>(`/api/v1/visual/tasks/${encodeURIComponent(taskId)}`);
  }

  async listVisualRecoveryEvents(): Promise<any[]> {
    return this.request<any[]>('/api/v1/visual/recovery-events');
  }

  // =========================================================================
  // Stage 19: Hybrid Computer Interaction & Multi-Method Automation
  // =========================================================================

  async getHybridStatus(): Promise<any> {
    return this.request<any>('/api/v1/hybrid/status');
  }

  async listHybridMethods(): Promise<InteractionMethod[]> {
    return this.request<InteractionMethod[]>('/api/v1/hybrid/methods');
  }

  async getHybridCapabilities(): Promise<any[]> {
    return this.request<any[]>('/api/v1/hybrid/capabilities');
  }

  async resolveHybridTarget(req: {
    target_hint?: string;
    session_id?: string;
    dom_selector?: string;
    window_title?: string;
    window_handle?: number;
    coordinates?: Record<string, any>;
    process_name?: string;
  }): Promise<InteractionTarget> {
    return this.request<InteractionTarget>('/api/v1/hybrid/targets/resolve', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async probeHybridMethods(target: InteractionTarget): Promise<Record<string, CapabilityProbe>> {
    return this.request<Record<string, CapabilityProbe>>('/api/v1/hybrid/methods/probe', {
      method: 'POST',
      body: JSON.stringify(target),
    });
  }

  async previewHybridRoute(req: {
    target: InteractionTarget;
    action_type?: string;
    preferred_method?: InteractionMethod;
  }): Promise<RoutingDecisionRecord> {
    return this.request<RoutingDecisionRecord>('/api/v1/hybrid/route/preview', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async observeHybrid(req: ObservationRequest): Promise<InteractionObservation> {
    return this.request<InteractionObservation>('/api/v1/hybrid/observe', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async executeHybridAction(action: InteractionAction): Promise<InteractionResult> {
    return this.request<InteractionResult>('/api/v1/hybrid/actions', {
      method: 'POST',
      body: JSON.stringify(action),
    });
  }

  async getHybridAction(actionId: string): Promise<InteractionResult> {
    return this.request<InteractionResult>(`/api/v1/hybrid/actions/${encodeURIComponent(actionId)}`);
  }

  async listHybridTasks(limit: number = 50): Promise<HybridTaskResponse[]> {
    return this.request<HybridTaskResponse[]>(`/api/v1/hybrid/tasks?limit=${limit}`);
  }

  async submitHybridTask(req: HybridTaskRequest): Promise<HybridTaskResponse> {
    return this.request<HybridTaskResponse>('/api/v1/hybrid/tasks', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getHybridTask(taskId: string): Promise<HybridTaskResponse> {
    return this.request<HybridTaskResponse>(`/api/v1/hybrid/tasks/${encodeURIComponent(taskId)}`);
  }

  async cancelHybridTask(taskId: string): Promise<{ task_id: string; status: string }> {
    return this.request<{ task_id: string; status: string }>(
      `/api/v1/hybrid/tasks/${encodeURIComponent(taskId)}/cancel`,
      { method: 'POST' }
    );
  }

  async getHybridTaskHistory(taskId: string): Promise<any> {
    return this.request<any>(`/api/v1/hybrid/tasks/${encodeURIComponent(taskId)}/history`);
  }

  async getHybridTaskRouting(taskId: string): Promise<RoutingDecisionRecord> {
    return this.request<RoutingDecisionRecord>(`/api/v1/hybrid/tasks/${encodeURIComponent(taskId)}/routing`);
  }

  async getHybridDiagnostics(): Promise<HybridDiagnosticsInfo> {
    return this.request<HybridDiagnosticsInfo>('/api/v1/hybrid/diagnostics');
  }

  async activateHybridKillswitch(reason?: string): Promise<{ status: string; reason: string }> {
    return this.request<{ status: string; reason: string }>('/api/v1/hybrid/killswitch/activate', {
      method: 'POST',
      body: JSON.stringify({ reason: reason || 'Operator hybrid killswitch activation' }),
    });
  }

  async deactivateHybridKillswitch(): Promise<{ status: string }> {
    return this.request<{ status: string }>('/api/v1/hybrid/killswitch/deactivate', {
      method: 'POST',
    });
  }

  // -------------------------------------------------------------------------
  // Stage 20: Workflow Reliability & Computer Action Recording Methods
  // -------------------------------------------------------------------------

  async startRecording(req: StartRecordingRequest): Promise<RecordingSession> {
    return this.request<RecordingSession>('/api/v1/reliability/recordings', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listRecordings(limit: number = 50): Promise<RecordingSession[]> {
    return this.request<RecordingSession[]>(`/api/v1/reliability/recordings?limit=${limit}`);
  }

  async getRecording(sessionId: string): Promise<RecordingSession> {
    return this.request<RecordingSession>(`/api/v1/reliability/recordings/${encodeURIComponent(sessionId)}`);
  }

  async pauseRecording(sessionId: string): Promise<RecordingSession> {
    return this.request<RecordingSession>(`/api/v1/reliability/recordings/${encodeURIComponent(sessionId)}/pause`, {
      method: 'POST',
    });
  }

  async resumeRecording(sessionId: string): Promise<RecordingSession> {
    return this.request<RecordingSession>(`/api/v1/reliability/recordings/${encodeURIComponent(sessionId)}/resume`, {
      method: 'POST',
    });
  }

  async stopRecording(sessionId: string): Promise<RecordingSession> {
    return this.request<RecordingSession>(`/api/v1/reliability/recordings/${encodeURIComponent(sessionId)}/stop`, {
      method: 'POST',
    });
  }

  async recordAction(sessionId: string, action: Partial<RecordedAction>): Promise<RecordedAction> {
    return this.request<RecordedAction>(`/api/v1/reliability/recordings/${encodeURIComponent(sessionId)}/actions`, {
      method: 'POST',
      body: JSON.stringify(action),
    });
  }

  async compileProcedure(req: CompileProcedureRequest): Promise<ReusableProcedure> {
    return this.request<ReusableProcedure>('/api/v1/reliability/procedures/compile', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listProcedures(category?: string, includeDeprecated: boolean = false): Promise<ReusableProcedure[]> {
    const params = new URLSearchParams();
    if (category) params.append('category', category);
    if (includeDeprecated) params.append('include_deprecated', 'true');
    const qs = params.toString() ? `?${params.toString()}` : '';
    return this.request<ReusableProcedure[]>(`/api/v1/reliability/procedures${qs}`);
  }

  async getProcedure(procedureId: string, version?: number): Promise<ReusableProcedure> {
    const qs = version !== undefined ? `?version=${version}` : '';
    return this.request<ReusableProcedure>(`/api/v1/reliability/procedures/${encodeURIComponent(procedureId)}${qs}`);
  }

  async updateProcedureDraft(procedureId: string, draft: Partial<ReusableProcedure>): Promise<ReusableProcedure> {
    return this.request<ReusableProcedure>(`/api/v1/reliability/procedures/${encodeURIComponent(procedureId)}`, {
      method: 'PUT',
      body: JSON.stringify(draft),
    });
  }

  async publishProcedureVersion(procedureId: string): Promise<ReusableProcedure> {
    return this.request<ReusableProcedure>(`/api/v1/reliability/procedures/${encodeURIComponent(procedureId)}/publish`, {
      method: 'POST',
    });
  }

  async branchProcedureDraft(procedureId: string): Promise<ReusableProcedure> {
    return this.request<ReusableProcedure>(`/api/v1/reliability/procedures/${encodeURIComponent(procedureId)}/branch`, {
      method: 'POST',
    });
  }

  async preflightProcedure(procedureId: string, args: Record<string, any> = {}, version?: number): Promise<PreflightReport> {
    return this.request<PreflightReport>(`/api/v1/reliability/procedures/${encodeURIComponent(procedureId)}/preflight`, {
      method: 'POST',
      body: JSON.stringify({ arguments: args, version }),
    });
  }

  async executeProcedure(
    procedureId: string,
    args: Record<string, any> = {},
    version?: number,
    mode: ReplayMode = 'automatic_authorized'
  ): Promise<ProcedureExecution> {
    return this.request<ProcedureExecution>('/api/v1/reliability/executions', {
      method: 'POST',
      body: JSON.stringify({ procedure_id: procedureId, version, arguments: args, mode }),
    });
  }

  async listExecutions(procedureId?: string, limit: number = 50): Promise<ProcedureExecution[]> {
    const params = new URLSearchParams();
    if (procedureId) params.append('procedure_id', procedureId);
    params.append('limit', String(limit));
    return this.request<ProcedureExecution[]>(`/api/v1/reliability/executions?${params.toString()}`);
  }

  async getExecution(executionId: string): Promise<ProcedureExecution> {
    return this.request<ProcedureExecution>(`/api/v1/reliability/executions/${encodeURIComponent(executionId)}`);
  }

  async listExecutionCheckpoints(executionId: string): Promise<ExecutionCheckpoint[]> {
    return this.request<ExecutionCheckpoint[]>(`/api/v1/reliability/executions/${encodeURIComponent(executionId)}/checkpoints`);
  }

  async getRecoveryPlan(executionId: string): Promise<RecoveryPlan> {
    return this.request<RecoveryPlan>(`/api/v1/reliability/executions/${encodeURIComponent(executionId)}/recovery-plan`);
  }

  async resumeExecution(executionId: string): Promise<ProcedureExecution> {
    return this.request<ProcedureExecution>(`/api/v1/reliability/executions/${encodeURIComponent(executionId)}/resume`, {
      method: 'POST',
    });
  }

  async getReliabilityDiagnostics(): Promise<ReliabilityDiagnosticsInfo> {
    return this.request<ReliabilityDiagnosticsInfo>('/api/v1/reliability/diagnostics');
  }

  // ================= Stage 21: Applicant Profile Intelligence =================

  async listApplicantProfiles(): Promise<ApplicantProfile[]> {
    return this.request<ApplicantProfile[]>('/api/v1/applicants');
  }

  async getApplicantProfile(profileId: string): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}`);
  }

  async createApplicantProfile(displayLabel: string = 'Primary Career Profile', ownerId?: string): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>('/api/v1/applicants', {
      method: 'POST',
      body: JSON.stringify({ display_label: displayLabel, owner_id: ownerId }),
    });
  }

  async updateApplicantProfileMeta(profileId: string, displayLabel: string, expectedVersion?: number): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}`, {
      method: 'PATCH',
      body: JSON.stringify({ display_label: displayLabel, expected_version: expectedVersion }),
    });
  }

  async updateApplicantIdentity(profileId: string, payload: { contact?: any; location?: any; eligibility?: any; expected_version?: number }): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}/identity`, {
      method: 'PATCH',
      body: JSON.stringify(payload),
    });
  }

  async listApplicantEducation(profileId: string): Promise<EducationRecord[]> {
    return this.request<EducationRecord[]>(`/api/v1/applicants/${encodeURIComponent(profileId)}/education`);
  }

  async addApplicantEducation(profileId: string, record: Partial<EducationRecord>): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}/education`, {
      method: 'POST',
      body: JSON.stringify(record),
    });
  }

  async deleteApplicantEducation(profileId: string, educationId: string): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}/education/${encodeURIComponent(educationId)}`, {
      method: 'DELETE',
    });
  }

  async listApplicantExperience(profileId: string): Promise<EmploymentRecord[]> {
    return this.request<EmploymentRecord[]>(`/api/v1/applicants/${encodeURIComponent(profileId)}/experience`);
  }

  async addApplicantExperience(profileId: string, record: Partial<EmploymentRecord>): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}/experience`, {
      method: 'POST',
      body: JSON.stringify(record),
    });
  }

  async deleteApplicantExperience(profileId: string, experienceId: string): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}/experience/${encodeURIComponent(experienceId)}`, {
      method: 'DELETE',
    });
  }

  async listApplicantSkills(profileId: string): Promise<SkillItem[]> {
    return this.request<SkillItem[]>(`/api/v1/applicants/${encodeURIComponent(profileId)}/skills`);
  }

  async upsertApplicantSkill(profileId: string, skill: Partial<SkillItem>): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}/skills`, {
      method: 'POST',
      body: JSON.stringify(skill),
    });
  }

  async deleteApplicantSkill(profileId: string, skillId: string): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}/skills/${encodeURIComponent(skillId)}`, {
      method: 'DELETE',
    });
  }

  async listApplicantProjects(profileId: string): Promise<ProjectRecord[]> {
    return this.request<ProjectRecord[]>(`/api/v1/applicants/${encodeURIComponent(profileId)}/projects`);
  }

  async addApplicantProject(profileId: string, project: Partial<ProjectRecord>): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}/projects`, {
      method: 'POST',
      body: JSON.stringify(project),
    });
  }

  async deleteApplicantProject(profileId: string, projectId: string): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}/projects/${encodeURIComponent(projectId)}`, {
      method: 'DELETE',
    });
  }

  async listApplicantCertifications(profileId: string): Promise<CertificationRecord[]> {
    return this.request<CertificationRecord[]>(`/api/v1/applicants/${encodeURIComponent(profileId)}/certifications`);
  }

  async addApplicantCertification(profileId: string, cert: Partial<CertificationRecord>): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}/certifications`, {
      method: 'POST',
      body: JSON.stringify(cert),
    });
  }

  async deleteApplicantCertification(profileId: string, certId: string): Promise<ApplicantProfile> {
    return this.request<ApplicantProfile>(`/api/v1/applicants/${encodeURIComponent(profileId)}/certifications/${encodeURIComponent(certId)}`, {
      method: 'DELETE',
    });
  }

  async listApplicantClaims(profileId: string, category?: string, status?: string): Promise<ApplicantClaim[]> {
    const params = new URLSearchParams();
    if (category) params.append('category', category);
    if (status) params.append('status', status);
    const qs = params.toString();
    return this.request<ApplicantClaim[]>(`/api/v1/applicants/${encodeURIComponent(profileId)}/claims${qs ? `?${qs}` : ''}`);
  }

  async confirmApplicantClaim(profileId: string, claimId: string, notes?: string): Promise<ApplicantClaim> {
    return this.request<ApplicantClaim>(`/api/v1/applicants/${encodeURIComponent(profileId)}/claims/${encodeURIComponent(claimId)}/confirm`, {
      method: 'POST',
      body: JSON.stringify({ notes }),
    });
  }

  async rejectApplicantClaim(profileId: string, claimId: string, reason?: string): Promise<ApplicantClaim> {
    return this.request<ApplicantClaim>(`/api/v1/applicants/${encodeURIComponent(profileId)}/claims/${encodeURIComponent(claimId)}/reject`, {
      method: 'POST',
      body: JSON.stringify({ reason }),
    });
  }

  async listApplicantConflicts(profileId: string): Promise<ProfileConflict[]> {
    return this.request<ProfileConflict[]>(`/api/v1/applicants/${encodeURIComponent(profileId)}/conflicts`);
  }

  async resolveApplicantConflict(profileId: string, conflictId: string, payload: { resolution_choice: string; chosen_claim_id?: string; manual_value?: any; rationale?: string }): Promise<ProfileConflict> {
    return this.request<ProfileConflict>(`/api/v1/applicants/${encodeURIComponent(profileId)}/conflicts/${encodeURIComponent(conflictId)}/resolve`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async listApplicantEvidence(profileId: string): Promise<EvidenceMetadata[]> {
    return this.request<EvidenceMetadata[]>(`/api/v1/applicants/${encodeURIComponent(profileId)}/evidence`);
  }

  async deleteApplicantEvidence(profileId: string, evidenceId: string): Promise<any> {
    return this.request<any>(`/api/v1/applicants/${encodeURIComponent(profileId)}/evidence/${encodeURIComponent(evidenceId)}`, {
      method: 'DELETE',
    });
  }

  async createApplicantImport(profileId: string, payload: { filename: string; raw_text?: string; content_base64?: string }): Promise<ImportJob> {
    return this.request<ImportJob>(`/api/v1/applicants/${encodeURIComponent(profileId)}/imports`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async getApplicantImport(profileId: string, importId: string): Promise<ImportJob> {
    return this.request<ImportJob>(`/api/v1/applicants/${encodeURIComponent(profileId)}/imports/${encodeURIComponent(importId)}`);
  }

  async reviewImportCandidate(profileId: string, importId: string, candidateId: string, action: string, modifiedData?: any, notes?: string): Promise<any> {
    return this.request<any>(`/api/v1/applicants/${encodeURIComponent(profileId)}/imports/${encodeURIComponent(importId)}/candidates/${encodeURIComponent(candidateId)}/review`, {
      method: 'POST',
      body: JSON.stringify({ action, modified_data: modifiedData, notes }),
    });
  }

  async getApplicantQualityReport(profileId: string): Promise<DataQualityReport> {
    return this.request<DataQualityReport>(`/api/v1/applicants/${encodeURIComponent(profileId)}/quality`);
  }

  async generateApplicantSnapshot(profileId: string, targetAgent: string, scopes?: string[]): Promise<ProfileSnapshot> {
    return this.request<ProfileSnapshot>(`/api/v1/applicants/${encodeURIComponent(profileId)}/snapshot`, {
      method: 'POST',
      body: JSON.stringify({ target_agent: targetAgent, authorized_scopes: scopes }),
    });
  }

  async exportApplicantProfile(profileId: string): Promise<any> {
    return this.request<any>(`/api/v1/applicants/${encodeURIComponent(profileId)}/export`, {
      method: 'POST',
    });
  }

  async getApplicantVersions(profileId: string): Promise<ProfileVersionRecord[]> {
    return this.request<ProfileVersionRecord[]>(`/api/v1/applicants/${encodeURIComponent(profileId)}/versions`);
  }

  // =========================================================================
  // Stage 22: GitHub & Technical Portfolio Intelligence
  // =========================================================================

  async getGitHubStatus(): Promise<GitHubStatusSummary> {
    return this.request<GitHubStatusSummary>('/api/v1/github/status');
  }

  async getGitHubDiagnostics(): Promise<GitHubDiagnostics> {
    return this.request<GitHubDiagnostics>('/api/v1/github/diagnostics');
  }

  async listGitHubConnections(profileId?: string): Promise<GitHubConnection[]> {
    const query = profileId ? `?profile_id=${encodeURIComponent(profileId)}` : '';
    return this.request<GitHubConnection[]>(`/api/v1/github/connections${query}`);
  }

  async connectGitHubAccount(payload: ConnectGitHubRequest): Promise<GitHubConnection> {
    return this.request<GitHubConnection>('/api/v1/github/connections', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async getGitHubConnection(connectionId: string): Promise<GitHubConnection> {
    return this.request<GitHubConnection>(`/api/v1/github/connections/${encodeURIComponent(connectionId)}`);
  }

  async disconnectGitHubAccount(connectionId: string): Promise<{ connection_id: string; disconnected: boolean }> {
    return this.request<{ connection_id: string; disconnected: boolean }>(`/api/v1/github/connections/${encodeURIComponent(connectionId)}/disconnect`, {
      method: 'POST',
    });
  }

  async getGitHubConnectionPermissions(connectionId: string): Promise<any> {
    return this.request<any>(`/api/v1/github/connections/${encodeURIComponent(connectionId)}/permissions`);
  }

  async listGitHubRepositories(connectionId?: string, onlySelected?: boolean): Promise<RepositoryMetadata[]> {
    const params = new URLSearchParams();
    if (connectionId) params.append('connection_id', connectionId);
    if (onlySelected) params.append('only_selected', 'true');
    const query = params.toString() ? `?${params.toString()}` : '';
    return this.request<RepositoryMetadata[]>(`/api/v1/github/repositories${query}`);
  }

  async discoverGitHubRepositories(connectionId: string): Promise<RepositoryMetadata[]> {
    return this.request<RepositoryMetadata[]>('/api/v1/github/repositories/discover', {
      method: 'POST',
      body: JSON.stringify({ connection_id: connectionId }),
    });
  }

  async addManualGitHubRepository(payload: ManualRepoRequest): Promise<RepositoryMetadata> {
    return this.request<RepositoryMetadata>('/api/v1/github/repositories/manual', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async getGitHubRepository(repoId: string): Promise<RepositoryMetadata> {
    return this.request<RepositoryMetadata>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}`);
  }

  async selectGitHubRepository(repoId: string, payload: SelectRepoRequest = { allow_source_inspection: true }): Promise<RepositoryMetadata> {
    return this.request<RepositoryMetadata>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/select`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async deselectGitHubRepository(repoId: string): Promise<RepositoryMetadata> {
    return this.request<RepositoryMetadata>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/deselect`, {
      method: 'POST',
    });
  }

  async syncGitHubRepository(repoId: string): Promise<RepositoryMetadata> {
    return this.request<RepositoryMetadata>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/sync`, {
      method: 'POST',
    });
  }

  async getGitHubRepositorySyncStatus(repoId: string): Promise<any> {
    return this.request<any>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/sync-status`);
  }

  async getGitHubRepositoryLanguages(repoId: string): Promise<{ repo_id: string; total_bytes: number; raw_bytes: Record<string, number>; percentages: Record<string, number> }> {
    return this.request<{ repo_id: string; total_bytes: number; raw_bytes: Record<string, number>; percentages: Record<string, number> }>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/languages`);
  }

  async getGitHubRepositoryTechnologies(repoId: string): Promise<TechnologyFinding[]> {
    return this.request<TechnologyFinding[]>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/technologies`);
  }

  async getGitHubRepositoryArchitecture(repoId: string): Promise<RepositoryArchitecture | null> {
    return this.request<RepositoryArchitecture | null>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/architecture`);
  }

  async getGitHubRepositoryContributions(repoId: string): Promise<ContributionFinding[]> {
    return this.request<ContributionFinding[]>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/contributions`);
  }

  async getGitHubRepositoryCommits(repoId: string): Promise<CommitEvidence[]> {
    return this.request<CommitEvidence[]>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/commits`);
  }

  async getGitHubRepositoryPullRequests(repoId: string): Promise<PullRequestEvidence[]> {
    return this.request<PullRequestEvidence[]>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/pull-requests`);
  }

  async getGitHubRepositoryTree(repoId: string, forceRefresh: boolean = false): Promise<SourceTreeEntry[]> {
    const query = forceRefresh ? '?force_refresh=true' : '';
    return this.request<SourceTreeEntry[]>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/tree${query}`);
  }

  async getGitHubRepositoryFile(repoId: string, path: string): Promise<FileContentSnippet> {
    return this.request<FileContentSnippet>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/file?path=${encodeURIComponent(path)}`);
  }

  async triggerGitHubRepositoryAnalysis(repoId: string): Promise<SyncJobRecord> {
    return this.request<SyncJobRecord>(`/api/v1/github/repositories/${encodeURIComponent(repoId)}/analyze`, {
      method: 'POST',
    });
  }

  async listGitHubAnalysisJobs(repoId?: string): Promise<SyncJobRecord[]> {
    const query = repoId ? `?repo_id=${encodeURIComponent(repoId)}` : '';
    return this.request<SyncJobRecord[]>(`/api/v1/github/analysis-jobs${query}`);
  }

  async getGitHubAnalysisJob(jobId: string): Promise<SyncJobRecord> {
    return this.request<SyncJobRecord>(`/api/v1/github/analysis-jobs/${encodeURIComponent(jobId)}`);
  }

  async listGitHubSkillCandidates(repoId?: string): Promise<CandidateSkill[]> {
    const query = repoId ? `?repo_id=${encodeURIComponent(repoId)}` : '';
    return this.request<CandidateSkill[]>(`/api/v1/github/skill-candidates${query}`);
  }

  async listGitHubProjectCandidates(repoId?: string): Promise<CandidateProject[]> {
    const query = repoId ? `?repo_id=${encodeURIComponent(repoId)}` : '';
    return this.request<CandidateProject[]>(`/api/v1/github/project-candidates${query}`);
  }

  async confirmGitHubSkillCandidate(candidateId: string, payload: ConfirmCandidateRequest = { profile_id: 'prof_primary_applicant' }): Promise<CandidateSkill> {
    return this.request<CandidateSkill>(`/api/v1/github/skill-candidates/${encodeURIComponent(candidateId)}/confirm`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async confirmGitHubProjectCandidate(candidateId: string, payload: ConfirmCandidateRequest = { profile_id: 'prof_primary_applicant' }): Promise<CandidateProject> {
    return this.request<CandidateProject>(`/api/v1/github/project-candidates/${encodeURIComponent(candidateId)}/confirm`, {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async rejectGitHubCandidate(candidateId: string): Promise<{ status: string; candidate_id: string }> {
    return this.request<{ status: string; candidate_id: string }>(`/api/v1/github/candidates/${encodeURIComponent(candidateId)}/reject`, {
      method: 'POST',
    });
  }

  // =========================================================================
  // Stage 23: Resume Intelligence & Professional Portfolio
  // =========================================================================

  async listResumes(resumeType?: string): Promise<ResumeDocument[]> {
    const query = resumeType ? `?resume_type=${encodeURIComponent(resumeType)}` : '';
    return this.request<ResumeDocument[]>(`/api/v1/resumes${query}`);
  }

  async createResume(req: ResumeCreateRequest): Promise<ResumeDocument> {
    return this.request<ResumeDocument>('/api/v1/resumes', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getResumesOverview(): Promise<ResumeOverviewStats> {
    return this.request<ResumeOverviewStats>('/api/v1/resumes/overview');
  }

  async getResume(resumeId: string): Promise<ResumeDocument> {
    return this.request<ResumeDocument>(`/api/v1/resumes/${encodeURIComponent(resumeId)}`);
  }

  async updateResume(resumeId: string, req: ResumeUpdateRequest): Promise<ResumeDocument> {
    return this.request<ResumeDocument>(`/api/v1/resumes/${encodeURIComponent(resumeId)}`, {
      method: 'PATCH',
      body: JSON.stringify(req),
    });
  }

  async deleteResume(resumeId: string): Promise<{ deleted: boolean }> {
    return this.request<{ deleted: boolean }>(`/api/v1/resumes/${encodeURIComponent(resumeId)}`, {
      method: 'DELETE',
    });
  }

  async duplicateResume(resumeId: string, newTitle?: string): Promise<ResumeDocument> {
    const query = newTitle ? `?new_title=${encodeURIComponent(newTitle)}` : '';
    return this.request<ResumeDocument>(`/api/v1/resumes/${encodeURIComponent(resumeId)}/duplicate${query}`, {
      method: 'POST',
    });
  }

  async tailorResume(resumeId: string, req: ResumeTailorRequest): Promise<{
    resume: ResumeDocument;
    evidence_mappings: RequirementEvidenceMapping[];
    matched_count: number;
    missing_count: number;
  }> {
    return this.request<{
      resume: ResumeDocument;
      evidence_mappings: RequirementEvidenceMapping[];
      matched_count: number;
      missing_count: number;
    }>(`/api/v1/resumes/${encodeURIComponent(resumeId)}/tailor`, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getResumeValidation(resumeId: string): Promise<{
    resume_id: string;
    issue_count: number;
    issues: any[];
    is_valid: boolean;
  }> {
    return this.request<{
      resume_id: string;
      issue_count: number;
      issues: any[];
      is_valid: boolean;
    }>(`/api/v1/resumes/${encodeURIComponent(resumeId)}/validation`);
  }

  async getResumeATSReport(resumeId: string): Promise<ATSReadabilityReport> {
    return this.request<ATSReadabilityReport>(`/api/v1/resumes/${encodeURIComponent(resumeId)}/ats-report`);
  }

  async getResumePreview(resumeId: string): Promise<{ resume_id: string; html: string }> {
    return this.request<{ resume_id: string; html: string }>(`/api/v1/resumes/${encodeURIComponent(resumeId)}/preview`);
  }

  async approveResume(resumeId: string): Promise<ResumeVersionRecord> {
    return this.request<ResumeVersionRecord>(`/api/v1/resumes/${encodeURIComponent(resumeId)}/approve`, {
      method: 'POST',
    });
  }

  async listResumeVersions(resumeId: string): Promise<ResumeVersionRecord[]> {
    return this.request<ResumeVersionRecord[]>(`/api/v1/resumes/${encodeURIComponent(resumeId)}/versions`);
  }

  async getResumeVersion(resumeId: string, versionId: string): Promise<ResumeVersionRecord> {
    return this.request<ResumeVersionRecord>(`/api/v1/resumes/${encodeURIComponent(resumeId)}/versions/${encodeURIComponent(versionId)}`);
  }

  async exportResume(resumeId: string, req: ResumeExportRequest): Promise<ExportArtifact> {
    return this.request<ExportArtifact>(`/api/v1/resumes/${encodeURIComponent(resumeId)}/export`, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listResumeExports(resumeId: string): Promise<ExportArtifact[]> {
    return this.request<ExportArtifact[]>(`/api/v1/resumes/${encodeURIComponent(resumeId)}/exports`);
  }

  async listResumeTemplates(): Promise<ResumeTemplateDefinition[]> {
    return this.request<ResumeTemplateDefinition[]>('/api/v1/resume-templates');
  }

  async getResumeTemplate(templateId: string): Promise<ResumeTemplateDefinition> {
    return this.request<ResumeTemplateDefinition>(`/api/v1/resume-templates/${encodeURIComponent(templateId)}`);
  }

  async analyzeJobDescription(req: JobDescriptionParseRequest): Promise<JobDescriptionSnapshot> {
    return this.request<JobDescriptionSnapshot>('/api/v1/job-descriptions/analyze', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getJobDescription(jobId: string): Promise<JobDescriptionSnapshot> {
    return this.request<JobDescriptionSnapshot>(`/api/v1/job-descriptions/${encodeURIComponent(jobId)}`);
  }

  async listPortfolios(): Promise<PortfolioDocument[]> {
    return this.request<PortfolioDocument[]>('/api/v1/portfolios');
  }

  async createPortfolio(req: PortfolioCreateRequest): Promise<PortfolioDocument> {
    return this.request<PortfolioDocument>('/api/v1/portfolios', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getPortfolio(portfolioId: string): Promise<PortfolioDocument> {
    return this.request<PortfolioDocument>(`/api/v1/portfolios/${encodeURIComponent(portfolioId)}`);
  }

  async updatePortfolio(portfolioId: string, req: PortfolioUpdateRequest): Promise<PortfolioDocument> {
    return this.request<PortfolioDocument>(`/api/v1/portfolios/${encodeURIComponent(portfolioId)}`, {
      method: 'PATCH',
      body: JSON.stringify(req),
    });
  }

  async exportPortfolioPdf(portfolioId: string): Promise<{ portfolio_id: string; file_path: string; format: string }> {
    return this.request<{ portfolio_id: string; file_path: string; format: string }>(`/api/v1/portfolios/${encodeURIComponent(portfolioId)}/export/pdf`, {
      method: 'POST',
    });
  }

  async exportPortfolioHtml(portfolioId: string): Promise<{ portfolio_id: string; file_path: string; format: string }> {
    return this.request<{ portfolio_id: string; file_path: string; format: string }>(`/api/v1/portfolios/${encodeURIComponent(portfolioId)}/export/html`, {
      method: 'POST',
    });
  }

  // =========================================================================
  // Stage 24: Recruitment Writing & Application Question Intelligence
  // =========================================================================

  async getWritingOverview(): Promise<WritingOverviewStats> {
    return this.request<WritingOverviewStats>('/api/v1/recruitment/writing/overview');
  }

  async listCoverLetters(): Promise<CoverLetterDocument[]> {
    return this.request<CoverLetterDocument[]>('/api/v1/cover-letters');
  }

  async getCoverLetter(id: string): Promise<CoverLetterDocument> {
    return this.request<CoverLetterDocument>(`/api/v1/cover-letters/${encodeURIComponent(id)}`);
  }

  async createCoverLetter(req: CoverLetterCreateRequest): Promise<CoverLetterDocument> {
    return this.request<CoverLetterDocument>('/api/v1/cover-letters', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async updateCoverLetter(id: string, req: CoverLetterUpdateRequest): Promise<CoverLetterDocument> {
    return this.request<CoverLetterDocument>(`/api/v1/cover-letters/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(req),
    });
  }

  async deleteCoverLetter(id: string): Promise<{ status: string; id: string }> {
    return this.request<{ status: string; id: string }>(`/api/v1/cover-letters/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
  }

  async generateCoverLetter(req: CoverLetterGenerateRequest): Promise<CoverLetterDocument> {
    return this.request<CoverLetterDocument>('/api/v1/cover-letters/generate', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async validateCoverLetter(id: string): Promise<{ is_valid: boolean; errors: string[]; warnings: string[]; total_words: number; verified_facts_count: number }> {
    return this.request<{ is_valid: boolean; errors: string[]; warnings: string[]; total_words: number; verified_facts_count: number }>(`/api/v1/cover-letters/${encodeURIComponent(id)}/validate`);
  }

  async approveCoverLetter(id: string): Promise<CoverLetterDocument> {
    return this.request<CoverLetterDocument>(`/api/v1/cover-letters/${encodeURIComponent(id)}/approve`, {
      method: 'POST',
    });
  }

  async listCoverLetterVersions(id: string): Promise<CoverLetterVersionRecord[]> {
    return this.request<CoverLetterVersionRecord[]>(`/api/v1/cover-letters/${encodeURIComponent(id)}/versions`);
  }

  async restoreCoverLetterVersion(id: string, versionNumber: number): Promise<CoverLetterDocument> {
    return this.request<CoverLetterDocument>(`/api/v1/cover-letters/${encodeURIComponent(id)}/versions/${versionNumber}/restore`, {
      method: 'POST',
    });
  }

  async exportCoverLetter(id: string, req: CoverLetterExportRequest): Promise<{ cover_letter_id: string; format: string; file_path: string; sha256_checksum: string; text_extracted?: string }> {
    return this.request<{ cover_letter_id: string; format: string; file_path: string; sha256_checksum: string; text_extracted?: string }>(`/api/v1/cover-letters/${encodeURIComponent(id)}/export`, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async rewriteCoverLetterParagraph(id: string, req: ParagraphRewriteRequest): Promise<{ paragraph_id: string; rewritten_text: string }> {
    return this.request<{ paragraph_id: string; rewritten_text: string }>(`/api/v1/cover-letters/${encodeURIComponent(id)}/rewrite-paragraph`, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listCoverLetterTemplates(): Promise<CoverLetterTemplateDefinition[]> {
    return this.request<CoverLetterTemplateDefinition[]>('/api/v1/cover-letter-templates');
  }

  async parseApplicationQuestions(req: QuestionParseRequest): Promise<ApplicationQuestionRecord[]> {
    return this.request<ApplicationQuestionRecord[]>('/api/v1/application-questions/parse', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listQuestionSets(): Promise<ApplicationQuestionSet[]> {
    return this.request<ApplicationQuestionSet[]>('/api/v1/application-questions/sets');
  }

  async getQuestionSet(id: string): Promise<ApplicationQuestionSet> {
    return this.request<ApplicationQuestionSet>(`/api/v1/application-questions/sets/${encodeURIComponent(id)}`);
  }

  async createQuestionSet(req: QuestionSetCreateRequest): Promise<ApplicationQuestionSet> {
    return this.request<ApplicationQuestionSet>('/api/v1/application-questions/sets', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async generateAnswersForQuestionSet(setId: string): Promise<ApplicationAnswer[]> {
    return this.request<ApplicationAnswer[]>(`/api/v1/application-questions/sets/${encodeURIComponent(setId)}/generate-answers`, {
      method: 'POST',
    });
  }

  async updateAnswer(setId: string, questionId: string, req: AnswerUpdateRequest): Promise<ApplicationAnswer> {
    return this.request<ApplicationAnswer>(`/api/v1/application-questions/sets/${encodeURIComponent(setId)}/questions/${encodeURIComponent(questionId)}/answer`, {
      method: 'PUT',
      body: JSON.stringify(req),
    });
  }

  async listAnswerLibrary(category?: string, search?: string): Promise<AnswerLibraryEntry[]> {
    const params = new URLSearchParams();
    if (category) params.set('category', category);
    if (search) params.set('search', search);
    const qs = params.toString();
    return this.request<AnswerLibraryEntry[]>(`/api/v1/application-answers/library${qs ? `?${qs}` : ''}`);
  }

  async createAnswerLibraryEntry(req: AnswerLibraryCreateRequest): Promise<AnswerLibraryEntry> {
    return this.request<AnswerLibraryEntry>('/api/v1/application-answers/library', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async updateAnswerLibraryEntry(id: string, req: AnswerLibraryUpdateRequest): Promise<AnswerLibraryEntry> {
    return this.request<AnswerLibraryEntry>(`/api/v1/application-answers/library/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(req),
    });
  }

  async previewAnswerReuse(id: string, req: AnswerReusePreviewRequest): Promise<{ original_template: string; resolved_text: string; target_employer?: string; target_role?: string; detected_placeholders: string[] }> {
    return this.request<{ original_template: string; resolved_text: string; target_employer?: string; target_role?: string; detected_placeholders: string[] }>(`/api/v1/application-answers/library/${encodeURIComponent(id)}/preview-reuse`, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async deleteAnswerLibraryEntry(id: string): Promise<{ status: string; id: string }> {
    return this.request<{ status: string; id: string }>(`/api/v1/application-answers/library/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
  }

  async checkAnswerLibraryFreshness(): Promise<{ total_entries: number; outdated_count: number; updated_entries?: string[] }> {
    return this.request<{ total_entries: number; outdated_count: number; updated_entries?: string[] }>('/api/v1/application-answers/library-check-freshness', {
      method: 'POST',
    });
  }

  async getMissingInformation(): Promise<MissingInformationItem[]> {
    return this.request<MissingInformationItem[]>('/api/v1/recruitment/writing/missing-information');
  }

  async getSensitiveDecisions(): Promise<SensitiveDecisionItem[]> {
    return this.request<SensitiveDecisionItem[]>('/api/v1/recruitment/writing/sensitive-decisions');
  }

  async recordUserAttestation(req: UserAttestationRequest): Promise<{ status: string; decision_id: string; timestamp: string }> {
    return this.request<{ status: string; decision_id: string; timestamp: string }>('/api/v1/application-sensitive-decisions/attest', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getWritingConflicts(): Promise<ConflictItem[]> {
    return this.request<ConflictItem[]>('/api/v1/recruitment/writing/conflicts');
  }

  async listWritingPackages(): Promise<ApplicationWritingPackage[]> {
    return this.request<ApplicationWritingPackage[]>('/api/v1/application-writing-packages');
  }

  async createWritingPackage(req: WritingPackageCreateRequest): Promise<ApplicationWritingPackage> {
    return this.request<ApplicationWritingPackage>('/api/v1/application-writing-packages', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getWritingPackage(id: string): Promise<ApplicationWritingPackage> {
    return this.request<ApplicationWritingPackage>(`/api/v1/application-writing-packages/${encodeURIComponent(id)}`);
  }

  async validateWritingPackage(id: string): Promise<{ is_valid: boolean; errors: string[]; warnings: string[]; ready_for_approval: boolean }> {
    return this.request<{ is_valid: boolean; errors: string[]; warnings: string[]; ready_for_approval: boolean }>(`/api/v1/application-writing-packages/${encodeURIComponent(id)}/validate`, {
      method: 'POST',
    });
  }

  async approveWritingPackage(id: string): Promise<ApplicationWritingPackage> {
    return this.request<ApplicationWritingPackage>(`/api/v1/application-writing-packages/${encodeURIComponent(id)}/approve`, {
      method: 'POST',
    });
  }

  // --- Recruitment Policy & Career Preferences (Stage 25) ---

  async listCareerStrategies(): Promise<CareerStrategy[]> {
    return this.request<CareerStrategy[]>('/api/v1/recruitment/career-strategies');
  }

  async getCareerStrategy(id: string): Promise<CareerStrategy> {
    return this.request<CareerStrategy>(`/api/v1/recruitment/career-strategies/${encodeURIComponent(id)}`);
  }

  async createCareerStrategy(req: CareerStrategyCreateRequest): Promise<CareerStrategy> {
    return this.request<CareerStrategy>('/api/v1/recruitment/career-strategies', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async updateCareerStrategy(id: string, req: CareerStrategyUpdateRequest): Promise<CareerStrategy> {
    return this.request<CareerStrategy>(`/api/v1/recruitment/career-strategies/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(req),
    });
  }

  async activateCareerStrategy(id: string): Promise<CareerStrategy> {
    return this.request<CareerStrategy>(`/api/v1/recruitment/career-strategies/${encodeURIComponent(id)}/activate`, {
      method: 'POST',
    });
  }

  async deleteCareerStrategy(id: string): Promise<{ status: string; id: string }> {
    return this.request<{ status: string; id: string }>(`/api/v1/recruitment/career-strategies/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
  }

  async getStrategyVersions(id: string): Promise<PolicyVersionSnapshot[]> {
    return this.request<PolicyVersionSnapshot[]>(`/api/v1/recruitment/career-strategies/${encodeURIComponent(id)}/versions`);
  }

  async getCareerPreferenceProfile(): Promise<CareerPreferenceProfile> {
    return this.request<CareerPreferenceProfile>('/api/v1/recruitment/career-profile');
  }

  async evaluateJobPolicy(job: Partial<JobOpportunityContext> & { title: string; employer_name: string }): Promise<RecruitmentDecision> {
    return this.request<RecruitmentDecision>('/api/v1/recruitment/policies/evaluate-job', {
      method: 'POST',
      body: JSON.stringify(job),
    });
  }

  async simulatePolicy(req: PolicySimulationRequest): Promise<PolicySimulationResponse> {
    return this.request<PolicySimulationResponse>('/api/v1/recruitment/policies/simulate', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async detectPolicyConflicts(strategyId?: string): Promise<PolicyConflictReport> {
    const query = strategyId ? `?strategy_id=${encodeURIComponent(strategyId)}` : '';
    return this.request<PolicyConflictReport>(`/api/v1/recruitment/policies/detect-conflicts${query}`);
  }

  async getAutonomyStatus(): Promise<AutonomyStatusResponse> {
    return this.request<AutonomyStatusResponse>('/api/v1/recruitment/autonomy/status');
  }

  async listStandingGrants(): Promise<StandingGrantRecord[]> {
    return this.request<StandingGrantRecord[]>('/api/v1/recruitment/autonomy/standing-grants');
  }

  async createStandingGrant(req: StandingGrantCreateRequest): Promise<StandingGrantRecord> {
    return this.request<StandingGrantRecord>('/api/v1/recruitment/autonomy/standing-grants', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async revokeStandingGrant(id: string, reason?: string): Promise<{ status: string; id: string; reason?: string }> {
    const query = reason ? `?reason=${encodeURIComponent(reason)}` : '';
    return this.request<{ status: string; id: string; reason?: string }>(`/api/v1/recruitment/autonomy/standing-grants/${encodeURIComponent(id)}/revoke${query}`, {
      method: 'POST',
    });
  }

  async getRecruitmentBudget(): Promise<RecruitmentBudget> {
    return this.request<RecruitmentBudget>('/api/v1/recruitment/budgets');
  }

  async updateRecruitmentBudget(req: Partial<RecruitmentBudget>): Promise<RecruitmentBudget> {
    return this.request<RecruitmentBudget>('/api/v1/recruitment/budgets', {
      method: 'PUT',
      body: JSON.stringify(req),
    });
  }

  async reserveBudgetSlot(req: BudgetReservationRequest): Promise<BudgetReservationResponse> {
    return this.request<BudgetReservationResponse>('/api/v1/recruitment/budgets/reserve', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async confirmBudgetSlot(req: BudgetConfirmationRequest): Promise<{ status: string; reservation_id: string }> {
    return this.request<{ status: string; reservation_id: string }>('/api/v1/recruitment/budgets/confirm', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async releaseBudgetSlot(req: BudgetReleaseRequest): Promise<{ status: string; reservation_id: string }> {
    return this.request<{ status: string; reservation_id: string }>('/api/v1/recruitment/budgets/release', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listReviewQueue(status?: string): Promise<ReviewQueueItem[]> {
    const query = status ? `?status=${encodeURIComponent(status)}` : '';
    return this.request<ReviewQueueItem[]>(`/api/v1/recruitment/review-queue${query}`);
  }

  async resolveReviewQueueItem(id: string, req: ReviewQueueResolutionRequest): Promise<ReviewQueueItem> {
    return this.request<ReviewQueueItem>(`/api/v1/recruitment/review-queue/${encodeURIComponent(id)}/resolve`, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listPolicyDecisions(limit: number = 50): Promise<RecruitmentDecision[]> {
    return this.request<RecruitmentDecision[]>(`/api/v1/recruitment/decisions?limit=${limit}`);
  }

  async getPolicyDecision(id: string): Promise<RecruitmentDecision> {
    return this.request<RecruitmentDecision>(`/api/v1/recruitment/decisions/${encodeURIComponent(id)}`);
  }

  async getPolicyDiagnostics(): Promise<PolicyDiagnosticsResponse> {
    return this.request<PolicyDiagnosticsResponse>('/api/v1/recruitment/policy-diagnostics');
  }

  // ---------------------------------------------------------------------------
  // Stage 26: Multi-Source Job Discovery Engine
  // ---------------------------------------------------------------------------
  async getDiscoveryOverview(): Promise<DiscoveryOverviewStats> {
    return this.request<DiscoveryOverviewStats>('/api/v1/recruitment/discovery/overview');
  }

  async getDiscoveryDiagnostics(): Promise<Record<string, any>> {
    return this.request<Record<string, any>>('/api/v1/recruitment/discovery/diagnostics');
  }

  async listDiscoveryConnectors(): Promise<ConnectorManifest[]> {
    return this.request<ConnectorManifest[]>('/api/v1/recruitment/discovery/connectors');
  }

  async getDiscoveryConnector(id: string): Promise<ConnectorManifest> {
    return this.request<ConnectorManifest>(`/api/v1/recruitment/discovery/connectors/${encodeURIComponent(id)}`);
  }

  async listJobSources(enabledOnly: boolean = false): Promise<JobSourceConfig[]> {
    return this.request<JobSourceConfig[]>(`/api/v1/recruitment/discovery/sources?enabled_only=${enabledOnly}`);
  }

  async getJobSource(id: string): Promise<JobSourceConfig> {
    return this.request<JobSourceConfig>(`/api/v1/recruitment/discovery/sources/${encodeURIComponent(id)}`);
  }

  async createJobSource(req: JobSourceCreateRequest): Promise<JobSourceConfig> {
    return this.request<JobSourceConfig>('/api/v1/recruitment/discovery/sources', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async updateJobSource(id: string, req: JobSourceUpdateRequest): Promise<JobSourceConfig> {
    return this.request<JobSourceConfig>(`/api/v1/recruitment/discovery/sources/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(req),
    });
  }

  async deleteJobSource(id: string): Promise<{ source_id: string; deleted: boolean }> {
    return this.request<{ source_id: string; deleted: boolean }>(`/api/v1/recruitment/discovery/sources/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
  }

  async validateJobSource(id: string): Promise<SourceValidationResult> {
    return this.request<SourceValidationResult>(`/api/v1/recruitment/discovery/sources/${encodeURIComponent(id)}/validate`, {
      method: 'POST',
    });
  }

  async refreshJobSource(id: string): Promise<JobSourceSnapshot> {
    return this.request<JobSourceSnapshot>(`/api/v1/recruitment/discovery/sources/${encodeURIComponent(id)}/refresh`, {
      method: 'POST',
    });
  }

  async getJobSourceHealth(id: string): Promise<JobSourceHealth> {
    return this.request<JobSourceHealth>(`/api/v1/recruitment/discovery/sources/${encodeURIComponent(id)}/health`);
  }

  async listEmployerCareerSources(enabledOnly: boolean = false): Promise<EmployerCareerSource[]> {
    return this.request<EmployerCareerSource[]>(`/api/v1/recruitment/discovery/employers?enabled_only=${enabledOnly}`);
  }

  async addEmployerCareerSource(req: EmployerCareerPageCreateRequest): Promise<EmployerCareerSource> {
    return this.request<EmployerCareerSource>('/api/v1/recruitment/discovery/employers', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async deleteEmployerCareerSource(id: string): Promise<{ employer_id: string; deleted: boolean }> {
    return this.request<{ employer_id: string; deleted: boolean }>(`/api/v1/recruitment/discovery/employers/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
  }

  async importJobUrl(req: UrlImportRequest): Promise<JobSourceObservation> {
    return this.request<JobSourceObservation>('/api/v1/recruitment/discovery/import/url', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async importJobManual(req: ManualImportRequest): Promise<JobSourceObservation> {
    return this.request<JobSourceObservation>('/api/v1/recruitment/discovery/import/manual', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listJobObservations(params?: {
    source_id?: string;
    availability?: PostingAvailability;
    prefilter?: PrefilterOutcome;
    query?: string;
    limit?: number;
  }): Promise<JobSourceObservation[]> {
    const q = new URLSearchParams();
    if (params?.source_id) q.set('source_id', params.source_id);
    if (params?.availability) q.set('availability', params.availability);
    if (params?.prefilter) q.set('prefilter', params.prefilter);
    if (params?.query) q.set('query', params.query);
    if (params?.limit) q.set('limit', String(params.limit));
    const qs = q.toString() ? `?${q.toString()}` : '';
    return this.request<JobSourceObservation[]>(`/api/v1/recruitment/discovery/postings${qs}`);
  }

  async getJobObservation(id: string): Promise<JobSourceObservation> {
    return this.request<JobSourceObservation>(`/api/v1/recruitment/discovery/postings/${encodeURIComponent(id)}`);
  }

  async listDiscoveryTasks(limit: number = 50): Promise<DiscoveryTaskRecord[]> {
    return this.request<DiscoveryTaskRecord[]>(`/api/v1/recruitment/discovery/tasks?limit=${limit}`);
  }

  async createDiscoveryTask(req: DiscoveryTaskCreateRequest): Promise<DiscoveryTaskRecord> {
    return this.request<DiscoveryTaskRecord>('/api/v1/recruitment/discovery/tasks', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getDiscoveryTask(id: string): Promise<DiscoveryTaskRecord> {
    return this.request<DiscoveryTaskRecord>(`/api/v1/recruitment/discovery/tasks/${encodeURIComponent(id)}`);
  }

  async cancelDiscoveryTask(id: string): Promise<{ task_id: string; cancelled: boolean }> {
    return this.request<{ task_id: string; cancelled: boolean }>(`/api/v1/recruitment/discovery/tasks/${encodeURIComponent(id)}/cancel`, {
      method: 'POST',
    });
  }

  async getDiscoverySettings(): Promise<DiscoverySettingsConfig> {
    return this.request<DiscoverySettingsConfig>('/api/v1/recruitment/discovery/settings');
  }

  async updateDiscoverySettings(req: DiscoverySettingsConfig): Promise<DiscoverySettingsConfig> {
    return this.request<DiscoverySettingsConfig>('/api/v1/recruitment/discovery/settings', {
      method: 'PUT',
      body: JSON.stringify(req),
    });
  }

  // -------------------------------------------------------------------------
  // Job Intelligence Methods (Stage 28)
  // -------------------------------------------------------------------------
  async getIntelligenceStatus(): Promise<Record<string, any>> {
    return this.request<Record<string, any>>('/api/v1/job-intelligence/status');
  }

  async getIntelligenceDiagnostics(): Promise<Record<string, any>> {
    return this.request<Record<string, any>>('/api/v1/job-intelligence/diagnostics');
  }

  async listAnalyzedJobs(status?: string, limit: number = 50, offset: number = 0): Promise<JobIntelligenceRecord[]> {
    const q = status ? `?status=${encodeURIComponent(status)}&limit=${limit}&offset=${offset}` : `?limit=${limit}&offset=${offset}`;
    return this.request<JobIntelligenceRecord[]>(`/api/v1/job-intelligence/jobs${q}`);
  }

  async getJobIntelligence(id: string): Promise<JobIntelligenceRecord> {
    return this.request<JobIntelligenceRecord>(`/api/v1/job-intelligence/jobs/${encodeURIComponent(id)}`);
  }

  async analyzeJob(id: string, force: boolean = false, useAi: boolean = true): Promise<JobIntelligenceRecord> {
    return this.request<JobIntelligenceRecord>(`/api/v1/job-intelligence/jobs/${encodeURIComponent(id)}/analyze`, {
      method: 'POST',
      body: JSON.stringify({ force, use_ai: useAi }),
    });
  }

  async analyzeJobsBatch(jobIds: string[], useAi: boolean = false): Promise<JobIntelligenceRecord[]> {
    return this.request<JobIntelligenceRecord[]>('/api/v1/job-intelligence/analyze-batch', {
      method: 'POST',
      body: JSON.stringify({ job_ids: jobIds, use_ai: useAi }),
    });
  }

  async getJobRequirements(id: string, category?: string): Promise<AtomicRequirement[]> {
    const q = category ? `?category=${encodeURIComponent(category)}` : '';
    return this.request<AtomicRequirement[]>(`/api/v1/job-intelligence/jobs/${encodeURIComponent(id)}/requirements${q}`);
  }

  async getJobSkills(id: string): Promise<StructuredSkill[]> {
    return this.request<StructuredSkill[]>(`/api/v1/job-intelligence/jobs/${encodeURIComponent(id)}/skills`);
  }

  async getJobEducation(id: string): Promise<EducationRequirement[]> {
    return this.request<EducationRequirement[]>(`/api/v1/job-intelligence/jobs/${encodeURIComponent(id)}/education`);
  }

  async getJobExperience(id: string): Promise<ExperienceRequirement[]> {
    return this.request<ExperienceRequirement[]>(`/api/v1/job-intelligence/jobs/${encodeURIComponent(id)}/experience`);
  }

  async getJobEmployment(id: string): Promise<EmploymentConditions> {
    return this.request<EmploymentConditions>(`/api/v1/job-intelligence/jobs/${encodeURIComponent(id)}/employment`);
  }

  async getJobCompensation(id: string): Promise<CompensationIntelligence> {
    return this.request<CompensationIntelligence>(`/api/v1/job-intelligence/jobs/${encodeURIComponent(id)}/compensation`);
  }

  async getJobEligibility(id: string): Promise<EligibilityConditions> {
    return this.request<EligibilityConditions>(`/api/v1/job-intelligence/jobs/${encodeURIComponent(id)}/eligibility`);
  }

  async getJobDeadlines(id: string): Promise<ApplicationInstructions> {
    return this.request<ApplicationInstructions>(`/api/v1/job-intelligence/jobs/${encodeURIComponent(id)}/deadlines`);
  }

  async getJobEvidence(id: string): Promise<RequirementEvidence[]> {
    return this.request<RequirementEvidence[]>(`/api/v1/job-intelligence/jobs/${encodeURIComponent(id)}/evidence`);
  }

  async getJobConflicts(id: string): Promise<ConflictRecord[]> {
    return this.request<ConflictRecord[]>(`/api/v1/job-intelligence/jobs/${encodeURIComponent(id)}/conflicts`);
  }

  async getReviewQueue(): Promise<JobIntelligenceReviewItem[]> {
    return this.request<JobIntelligenceReviewItem[]>('/api/v1/job-intelligence/review-queue');
  }

  async resolveReviewItem(id: string, decision: ReviewStatus, notes?: string): Promise<JobIntelligenceReviewItem> {
    return this.request<JobIntelligenceReviewItem>(`/api/v1/job-intelligence/reviews/${encodeURIComponent(id)}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ decision, notes }),
    });
  }

  // ---------------------------------------------------------------------------
  // Stage 29 Applicant-to-Job Matching & Ranking API
  // ---------------------------------------------------------------------------

  async getMatchingStatus(): Promise<Record<string, any>> {
    return this.request<Record<string, any>>('/api/v1/job-matching/status');
  }

  async listMatchResults(profileId?: string, isCurrentOnly: boolean = true): Promise<JobMatchEvaluation[]> {
    const q = profileId ? `?profile_id=${encodeURIComponent(profileId)}&is_current_only=${isCurrentOnly}` : `?is_current_only=${isCurrentOnly}`;
    return this.request<JobMatchEvaluation[]>(`/api/v1/job-matching/results${q}`);
  }

  async evaluateJobMatch(req: MatchEvaluationRequest): Promise<JobMatchEvaluation> {
    return this.request<JobMatchEvaluation>('/api/v1/job-matching/evaluate', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async evaluateJobBatch(jobIds: string[], profileId?: string, careerStrategyId?: string, rubricId?: string, force: boolean = false): Promise<JobMatchEvaluation[]> {
    return this.request<JobMatchEvaluation[]>('/api/v1/job-matching/evaluate-batch', {
      method: 'POST',
      body: JSON.stringify({
        job_ids: jobIds,
        profile_id: profileId,
        career_strategy_id: careerStrategyId,
        rubric_id: rubricId,
        force,
      }),
    });
  }

  async getMatchEvaluation(id: string): Promise<JobMatchEvaluation> {
    return this.request<JobMatchEvaluation>(`/api/v1/job-matching/results/${encodeURIComponent(id)}`);
  }

  async getOpportunityRankings(profileId?: string, strategyId?: string, rubricId?: string): Promise<{ items: RankedOpportunityItem[]; overview: RankingOverview }> {
    const params = new URLSearchParams();
    if (profileId) params.append('profile_id', profileId);
    if (strategyId) params.append('strategy_id', strategyId);
    if (rubricId) params.append('rubric_id', rubricId);
    const qs = params.toString() ? `?${params.toString()}` : '';
    return this.request<{ items: RankedOpportunityItem[]; overview: RankingOverview }>(`/api/v1/job-matching/rankings${qs}`);
  }

  async generateRankings(profileId?: string): Promise<{ items: RankedOpportunityItem[]; overview: RankingOverview }> {
    const q = profileId ? `?profile_id=${encodeURIComponent(profileId)}` : '';
    return this.request<{ items: RankedOpportunityItem[]; overview: RankingOverview }>(`/api/v1/job-matching/rankings/generate${q}`, {
      method: 'POST',
    });
  }

  async listMatchingRubrics(): Promise<RubricConfig[]> {
    return this.request<RubricConfig[]>('/api/v1/job-matching/rubrics');
  }

  async compareCandidateJobs(jobIds: string[], profileId?: string): Promise<JobComparisonMatrix> {
    return this.request<JobComparisonMatrix>('/api/v1/job-matching/compare', {
      method: 'POST',
      body: JSON.stringify({ canonical_job_ids: jobIds, profile_id: profileId }),
    });
  }

  async simulateMatchingScenario(req: SimulationRequest): Promise<SimulationResponse> {
    return this.request<SimulationResponse>('/api/v1/job-matching/simulate', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getMatchingReviewQueue(): Promise<Array<Record<string, any>>> {
    return this.request<Array<Record<string, any>>>('/api/v1/job-matching/review-queue');
  }

  async resolveMatchingReviewItem(id: string, notes: string, decision: string): Promise<Record<string, any>> {
    return this.request<Record<string, any>>(`/api/v1/job-matching/reviews/${encodeURIComponent(id)}/resolve`, {
      method: 'POST',
      body: JSON.stringify({ resolution_notes: notes, decision }),
    });
  }

  // ---------------------------------------------------------------------------
  // Stage 30 Continuous Recruitment Monitoring & Opportunity Prioritization
  // ---------------------------------------------------------------------------

  async getMonitoringStatus(): Promise<MonitoringOverviewKPIs> {
    return this.request<MonitoringOverviewKPIs>('/api/v1/recruitment-monitoring/status');
  }

  async listMonitoringProfiles(): Promise<MonitoringProfileData[]> {
    return this.request<MonitoringProfileData[]>('/api/v1/recruitment-monitoring/profiles');
  }

  async createMonitoringProfile(req: MonitoringProfileCreateRequest): Promise<MonitoringProfileData> {
    return this.request<MonitoringProfileData>('/api/v1/recruitment-monitoring/profiles', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getMonitoringProfile(id: string): Promise<MonitoringProfileData> {
    return this.request<MonitoringProfileData>(`/api/v1/recruitment-monitoring/profiles/${encodeURIComponent(id)}`);
  }

  async updateMonitoringProfile(id: string, req: MonitoringProfileUpdateRequest): Promise<MonitoringProfileData> {
    return this.request<MonitoringProfileData>(`/api/v1/recruitment-monitoring/profiles/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(req),
    });
  }

  async listJobWatches(profileId?: string, status?: string): Promise<JobWatchData[]> {
    const params = new URLSearchParams();
    if (profileId) params.append('profile_id', profileId);
    if (status) params.append('status', status);
    const qs = params.toString() ? `?${params.toString()}` : '';
    return this.request<JobWatchData[]>(`/api/v1/recruitment-monitoring/watches${qs}`);
  }

  async createJobWatch(req: JobWatchCreateRequest): Promise<JobWatchData> {
    return this.request<JobWatchData>('/api/v1/recruitment-monitoring/watches', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getJobWatch(id: string): Promise<JobWatchData> {
    return this.request<JobWatchData>(`/api/v1/recruitment-monitoring/watches/${encodeURIComponent(id)}`);
  }

  async updateJobWatch(id: string, req: JobWatchUpdateRequest): Promise<JobWatchData> {
    return this.request<JobWatchData>(`/api/v1/recruitment-monitoring/watches/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(req),
    });
  }

  async deleteJobWatch(id: string): Promise<void> {
    await this.request<void>(`/api/v1/recruitment-monitoring/watches/${encodeURIComponent(id)}`, {
      method: 'DELETE',
    });
  }

  async validateJobWatch(id: string): Promise<{ valid: boolean; watch_id: string; status: string }> {
    return this.request<{ valid: boolean; watch_id: string; status: string }>(
      `/api/v1/recruitment-monitoring/watches/${encodeURIComponent(id)}/validate`,
      { method: 'POST' }
    );
  }

  async activateJobWatch(id: string): Promise<JobWatchData> {
    return this.request<JobWatchData>(
      `/api/v1/recruitment-monitoring/watches/${encodeURIComponent(id)}/activate`,
      { method: 'POST' }
    );
  }

  async pauseJobWatch(id: string): Promise<JobWatchData> {
    return this.request<JobWatchData>(
      `/api/v1/recruitment-monitoring/watches/${encodeURIComponent(id)}/pause`,
      { method: 'POST' }
    );
  }

  async resumeJobWatch(id: string): Promise<JobWatchData> {
    return this.request<JobWatchData>(
      `/api/v1/recruitment-monitoring/watches/${encodeURIComponent(id)}/resume`,
      { method: 'POST' }
    );
  }

  async runWatchNow(id: string): Promise<MonitoringRunData> {
    return this.request<MonitoringRunData>(
      `/api/v1/recruitment-monitoring/watches/${encodeURIComponent(id)}/run-now`,
      { method: 'POST' }
    );
  }

  async previewWatchSchedule(id: string): Promise<SchedulePreviewResponse> {
    return this.request<SchedulePreviewResponse>(
      `/api/v1/recruitment-monitoring/watches/${encodeURIComponent(id)}/schedule-preview`
    );
  }

  async listMonitoringRuns(watchId?: string, limit: number = 50, offset: number = 0): Promise<MonitoringRunData[]> {
    const params = new URLSearchParams();
    if (watchId) params.append('watch_id', watchId);
    params.append('limit', String(limit));
    params.append('offset', String(offset));
    return this.request<MonitoringRunData[]>(`/api/v1/recruitment-monitoring/runs?${params.toString()}`);
  }

  async getMonitoringRun(id: string): Promise<MonitoringRunData> {
    return this.request<MonitoringRunData>(`/api/v1/recruitment-monitoring/runs/${encodeURIComponent(id)}`);
  }

  async cancelMonitoringRun(id: string): Promise<{ cancelled: boolean; run_id: string }> {
    return this.request<{ cancelled: boolean; run_id: string }>(
      `/api/v1/recruitment-monitoring/runs/${encodeURIComponent(id)}/cancel`,
      { method: 'POST' }
    );
  }

  async listOpportunityQueue(params?: {
    priority?: string;
    status?: string;
    ready?: boolean;
    limit?: number;
    offset?: number;
  }): Promise<OpportunityQueueEntryData[]> {
    const query = new URLSearchParams();
    if (params?.priority) query.append('priority', params.priority);
    if (params?.status) query.append('queue_status', params.status);
    if (params?.ready !== undefined) query.append('ready_for_preparation', String(params.ready));
    if (params?.limit) query.append('limit', String(params.limit));
    if (params?.offset) query.append('offset', String(params.offset));
    const qs = query.toString() ? `?${query.toString()}` : '';
    return this.request<OpportunityQueueEntryData[]>(`/api/v1/recruitment-monitoring/opportunities${qs}`);
  }

  async getOpportunityQueueEntry(id: string): Promise<OpportunityQueueEntryData> {
    return this.request<OpportunityQueueEntryData>(`/api/v1/recruitment-monitoring/opportunities/${encodeURIComponent(id)}`);
  }

  async updateOpportunityQueueEntry(
    id: string,
    req: OpportunityQueueUpdateRequest
  ): Promise<OpportunityQueueEntryData> {
    return this.request<OpportunityQueueEntryData>(
      `/api/v1/recruitment-monitoring/opportunities/${encodeURIComponent(id)}`,
      {
        method: 'PATCH',
        body: JSON.stringify(req),
      }
    );
  }

  async listJobChanges(canonicalJobId?: string, limit: number = 50): Promise<JobChangeEventData[]> {
    const query = new URLSearchParams();
    if (canonicalJobId) query.append('canonical_job_id', canonicalJobId);
    query.append('limit', String(limit));
    return this.request<JobChangeEventData[]>(`/api/v1/recruitment-monitoring/job-changes?${query.toString()}`);
  }

  async listMonitoringAlerts(unreadOnly: boolean = false, limit: number = 50, offset: number = 0): Promise<AlertEventData[]> {
    const query = new URLSearchParams();
    if (unreadOnly) query.append('unread_only', 'true');
    query.append('limit', String(limit));
    query.append('offset', String(offset));
    return this.request<AlertEventData[]>(`/api/v1/recruitment-monitoring/alerts?${query.toString()}`);
  }

  async listMonitoringAlertRules(): Promise<AlertRuleData[]> {
    return this.request<AlertRuleData[]>('/api/v1/recruitment-monitoring/alert-rules');
  }

  async createMonitoringAlertRule(req: AlertRuleCreateRequest): Promise<AlertRuleData> {
    return this.request<AlertRuleData>('/api/v1/recruitment-monitoring/alert-rules', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async updateMonitoringAlertRule(id: string, req: AlertRuleUpdateRequest): Promise<AlertRuleData> {
    return this.request<AlertRuleData>(`/api/v1/recruitment-monitoring/alert-rules/${encodeURIComponent(id)}`, {
      method: 'PATCH',
      body: JSON.stringify(req),
    });
  }

  async acknowledgeMonitoringAlert(id: string): Promise<{ acknowledged: boolean; alert_id: string }> {
    return this.request<{ acknowledged: boolean; alert_id: string }>(
      `/api/v1/recruitment-monitoring/alerts/${encodeURIComponent(id)}/acknowledge`,
      { method: 'POST' }
    );
  }

  async dismissMonitoringAlert(id: string): Promise<{ dismissed: boolean; alert_id: string }> {
    return this.request<{ dismissed: boolean; alert_id: string }>(
      `/api/v1/recruitment-monitoring/alerts/${encodeURIComponent(id)}/dismiss`,
      { method: 'POST' }
    );
  }

  async listMonitoringNotifications(status?: string, limit: number = 50): Promise<NotificationOutboxData[]> {
    const query = new URLSearchParams();
    if (status) query.append('status', status);
    query.append('limit', String(limit));
    return this.request<NotificationOutboxData[]>(`/api/v1/recruitment-monitoring/notifications?${query.toString()}`);
  }

  async markMonitoringNotificationRead(id: string): Promise<{ read: boolean; notification_id: string }> {
    return this.request<{ read: boolean; notification_id: string }>(
      `/api/v1/recruitment-monitoring/notifications/${encodeURIComponent(id)}/read`,
      { method: 'POST' }
    );
  }

  async getMonitoringSourceHealth(): Promise<any[]> {
    return this.request<any[]>('/api/v1/recruitment-monitoring/sources/health');
  }

  async getMonitoringWorkerHealth(): Promise<ComponentHealthData[]> {
    return this.request<ComponentHealthData[]>('/api/v1/recruitment-monitoring/workers/health');
  }

  async getMonitoringMetrics(): Promise<MonitoringMetricsData> {
    return this.request<MonitoringMetricsData>('/api/v1/recruitment-monitoring/metrics');
  }

  async getMonitoringDiagnostics(): Promise<DiagnosticsReport> {
    return this.request<DiagnosticsReport>('/api/v1/recruitment-monitoring/diagnostics');
  }

  async getMonitoringSettings(): Promise<MonitoringSettingsData> {
    return this.request<MonitoringSettingsData>('/api/v1/recruitment-monitoring/settings');
  }

  async updateMonitoringSettings(req: MonitoringSettingsUpdateRequest): Promise<MonitoringSettingsData> {
    return this.request<MonitoringSettingsData>('/api/v1/recruitment-monitoring/settings', {
      method: 'PATCH',
      body: JSON.stringify(req),
    });
  }

  // ---------------------------------------------------------------------------
  // Stage 27: Multi-Source Job Aggregation & Canonical Database Engine
  // ---------------------------------------------------------------------------
  async getAggregationStatus(): Promise<AggregationOverviewStats> {
    return this.request<AggregationOverviewStats>('/api/v1/job-aggregation/status');
  }

  async getAggregationDiagnostics(): Promise<AggregationDiagnosticsReport> {
    return this.request<AggregationDiagnosticsReport>('/api/v1/job-aggregation/diagnostics');
  }

  async listCanonicalJobs(params?: {
    query?: string;
    status?: string;
    employer_id?: string;
    work_arrangement?: string;
    limit?: number;
    offset?: number;
  }): Promise<CanonicalJobRecord[]> {
    const q = new URLSearchParams();
    if (params?.query) q.append('query', params.query);
    if (params?.status) q.append('status', params.status);
    if (params?.employer_id) q.append('employer_id', params.employer_id);
    if (params?.work_arrangement) q.append('work_arrangement', params.work_arrangement);
    if (params?.limit) q.append('limit', String(params.limit));
    if (params?.offset) q.append('offset', String(params.offset));
    const qs = q.toString() ? `?${q.toString()}` : '';
    return this.request<CanonicalJobRecord[]>(`/api/v1/job-aggregation/jobs${qs}`);
  }

  async getCanonicalJob(id: string): Promise<CanonicalJobRecord> {
    return this.request<CanonicalJobRecord>(`/api/v1/job-aggregation/jobs/${encodeURIComponent(id)}`);
  }

  async getCanonicalJobSources(id: string): Promise<CanonicalJobSourceLinkRecord[]> {
    return this.request<CanonicalJobSourceLinkRecord[]>(`/api/v1/job-aggregation/jobs/${encodeURIComponent(id)}/sources`);
  }

  async getCanonicalJobHistory(id: string): Promise<Array<Record<string, any>>> {
    return this.request<Array<Record<string, any>>>(`/api/v1/job-aggregation/jobs/${encodeURIComponent(id)}/history`);
  }

  async getCanonicalJobConflicts(id: string): Promise<CanonicalJobConflictRecord[]> {
    return this.request<CanonicalJobConflictRecord[]>(`/api/v1/job-aggregation/jobs/${encodeURIComponent(id)}/conflicts`);
  }

  async getCanonicalJobRelationships(id: string): Promise<Array<Record<string, any>>> {
    return this.request<Array<Record<string, any>>>(`/api/v1/job-aggregation/jobs/${encodeURIComponent(id)}/relationships`);
  }

  async processObservation(observation: Record<string, any>, autoMerge: boolean = true): Promise<CanonicalJobRecord> {
    return this.request<CanonicalJobRecord>(`/api/v1/job-aggregation/process?auto_merge=${autoMerge}`, {
      method: 'POST',
      body: JSON.stringify(observation),
    });
  }

  async processBatchObservations(observations: Array<Record<string, any>>, autoMerge: boolean = true): Promise<AggregationTaskRecord> {
    return this.request<AggregationTaskRecord>(`/api/v1/job-aggregation/process-batch?auto_merge=${autoMerge}`, {
      method: 'POST',
      body: JSON.stringify(observations),
    });
  }

  async syncFromDiscovery(limit: number = 100): Promise<AggregationTaskRecord> {
    return this.request<AggregationTaskRecord>(`/api/v1/job-aggregation/sync-from-discovery?limit=${limit}`, {
      method: 'POST',
    });
  }

  async listAggregationTasks(limit: number = 50): Promise<Array<Record<string, any>>> {
    return this.request<Array<Record<string, any>>>(`/api/v1/job-aggregation/tasks?limit=${limit}`);
  }

  async listDuplicateCandidates(status?: string, limit: number = 50, offset: number = 0): Promise<DuplicateCandidateRecord[]> {
    const q = new URLSearchParams();
    if (status) q.append('status', status);
    if (limit) q.append('limit', String(limit));
    if (offset) q.append('offset', String(offset));
    const qs = q.toString() ? `?${q.toString()}` : '';
    return this.request<DuplicateCandidateRecord[]>(`/api/v1/job-aggregation/duplicates${qs}`);
  }

  async getDuplicateCandidate(id: string): Promise<DuplicateCandidateRecord> {
    return this.request<DuplicateCandidateRecord>(`/api/v1/job-aggregation/duplicates/${encodeURIComponent(id)}`);
  }

  async submitDuplicateReview(
    id: string,
    decision: DuplicateAction,
    reason: string = 'User reviewed duplicate candidate',
    actor: string = 'desktop_user',
  ): Promise<{ success: boolean; candidate_id: string; decision: string }> {
    return this.request<{ success: boolean; candidate_id: string; decision: string }>(
      `/api/v1/job-aggregation/duplicates/${encodeURIComponent(id)}/review`,
      {
        method: 'POST',
        body: JSON.stringify({ decision, reason, decided_by: actor }),
      },
    );
  }

  async previewMergeJobs(survivingJobId: string, supersededJobId: string): Promise<MergePreviewResponse> {
    return this.request<MergePreviewResponse>('/api/v1/job-aggregation/jobs/merge-preview', {
      method: 'POST',
      body: JSON.stringify({ surviving_job_id: survivingJobId, superseded_job_id: supersededJobId }),
    });
  }

  async executeMergeJobs(
    survivingJobId: string,
    supersededJobId: string,
    actor: string = 'desktop_user',
    reason: string = 'Manual duplicate merge',
  ): Promise<MergeExecuteResponse> {
    return this.request<MergeExecuteResponse>('/api/v1/job-aggregation/jobs/merge', {
      method: 'POST',
      body: JSON.stringify({ surviving_job_id: survivingJobId, superseded_job_id: supersededJobId, actor, reason }),
    });
  }

  async previewSplitJob(jobId: string): Promise<SplitPreviewResponse> {
    return this.request<SplitPreviewResponse>(`/api/v1/job-aggregation/jobs/${encodeURIComponent(jobId)}/split-preview`, {
      method: 'POST',
    });
  }

  async executeSplitJob(
    jobId: string,
    sourceLinkIdsToDetach: string[],
    actor: string = 'desktop_user',
    reason: string = 'Manual source split',
  ): Promise<SplitExecuteResponse> {
    return this.request<SplitExecuteResponse>(`/api/v1/job-aggregation/jobs/${encodeURIComponent(jobId)}/split`, {
      method: 'POST',
      body: JSON.stringify({ source_link_ids_to_detach: sourceLinkIdsToDetach, actor, reason }),
    });
  }

  async listCanonicalEmployers(params?: { query?: string; status?: string; limit?: number; offset?: number }): Promise<CanonicalEmployerRecord[]> {
    const q = new URLSearchParams();
    if (params?.query) q.append('query', params.query);
    if (params?.status) q.append('status', params.status);
    if (params?.limit) q.append('limit', String(params.limit));
    if (params?.offset) q.append('offset', String(params.offset));
    const qs = q.toString() ? `?${q.toString()}` : '';
    return this.request<CanonicalEmployerRecord[]>(`/api/v1/job-aggregation/employers${qs}`);
  }

  async getCanonicalEmployer(id: string): Promise<CanonicalEmployerRecord> {
    return this.request<CanonicalEmployerRecord>(`/api/v1/job-aggregation/employers/${encodeURIComponent(id)}`);
  }

  async getEmployerEvidence(id: string): Promise<Array<Record<string, any>>> {
    return this.request<Array<Record<string, any>>>(`/api/v1/job-aggregation/employers/${encodeURIComponent(id)}/evidence`);
  }

  async resolveEmployer(params: { raw_name: string; source_url?: string; provider?: string }): Promise<CanonicalEmployerRecord> {
    const q = new URLSearchParams();
    q.append('raw_name', params.raw_name);
    if (params.source_url) q.append('source_url', params.source_url);
    if (params.provider) q.append('provider', params.provider);
    return this.request<CanonicalEmployerRecord>(`/api/v1/job-aggregation/employers/resolve?${q.toString()}`, {
      method: 'POST',
    });
  }

  async correctEmployer(id: string, req: Record<string, any>): Promise<CanonicalEmployerRecord> {
    return this.request<CanonicalEmployerRecord>(`/api/v1/job-aggregation/employers/${encodeURIComponent(id)}/correct`, {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async listGlobalFieldConflicts(unresolvedOnly: boolean = true, limit: number = 50, offset: number = 0): Promise<Array<Record<string, any>>> {
    return this.request<Array<Record<string, any>>>(
      `/api/v1/job-aggregation/conflicts?unresolved_only=${unresolvedOnly}&limit=${limit}&offset=${offset}`,
    );
  }

  async resolveFieldConflict(
    conflictId: string,
    chosenValue: any,
    note: string = 'Resolved in desktop UI',
    actor: string = 'desktop_user',
  ): Promise<{ status: string; conflict_id: string }> {
    return this.request<{ status: string; conflict_id: string }>(
      `/api/v1/job-aggregation/conflicts/${encodeURIComponent(conflictId)}/resolve`,
      {
        method: 'POST',
        body: JSON.stringify({ chosen_value: chosenValue, resolution_note: note, resolved_by: actor }),
      },
    );
  }

  async getAggregationSettings(): Promise<AggregationSettingsConfig> {
    return this.request<AggregationSettingsConfig>('/api/v1/job-aggregation/settings');
  }

  async updateAggregationSettings(settings: AggregationSettingsConfig): Promise<AggregationSettingsConfig> {
    return this.request<AggregationSettingsConfig>('/api/v1/job-aggregation/settings', {
      method: 'PUT',
      body: JSON.stringify(settings),
    });
  }

  // =========================================================================
  // Stage 31: Application Preparation & Workflow API Methods
  // =========================================================================

  async getPreparationOverview(): Promise<PreparationOverviewStats> {
    return this.request<PreparationOverviewStats>('/api/v1/application-preparation/status');
  }

  async listIntents(params: {
    applicant_profile_id?: string;
    status?: string;
    limit?: number;
    offset?: number;
  } = {}): Promise<{ items: IntentResponse[]; total: number; limit: number; offset: number }> {
    const q = new URLSearchParams();
    if (params.applicant_profile_id) q.append('applicant_profile_id', params.applicant_profile_id);
    if (params.status) q.append('status', params.status);
    if (params.limit) q.append('limit', params.limit.toString());
    if (params.offset) q.append('offset', params.offset.toString());
    return this.request<{ items: IntentResponse[]; total: number; limit: number; offset: number }>(
      `/api/v1/application-preparation/intents?${q.toString()}`
    );
  }

  async createIntent(req: IntentCreateRequest): Promise<IntentResponse & { is_new?: boolean }> {
    return this.request<IntentResponse & { is_new?: boolean }>('/api/v1/application-preparation/intents', {
      method: 'POST',
      body: JSON.stringify(req),
    });
  }

  async getIntent(id: string): Promise<IntentResponse> {
    return this.request<IntentResponse>(`/api/v1/application-preparation/intents/${encodeURIComponent(id)}`);
  }

  async cancelIntent(id: string, reason: string = 'Cancelled in desktop UI'): Promise<IntentResponse> {
    return this.request<IntentResponse>(
      `/api/v1/application-preparation/intents/${encodeURIComponent(id)}/cancel?reason=${encodeURIComponent(reason)}`,
      { method: 'POST' }
    );
  }

  async prepareDossierForIntent(intentId: string): Promise<DossierResponse> {
    return this.request<DossierResponse>(
      `/api/v1/application-preparation/intents/${encodeURIComponent(intentId)}/prepare`,
      { method: 'POST' }
    );
  }

  async runApplicationPreflight(intentId: string): Promise<ApplicationPreflightReport> {
    return this.request<ApplicationPreflightReport>(
      `/api/v1/application-preparation/preflight?intent_id=${encodeURIComponent(intentId)}`,
      { method: 'POST' }
    );
  }

  async listDossiers(intentId?: string): Promise<DossierResponse[]> {
    const q = intentId ? `?intent_id=${encodeURIComponent(intentId)}` : '';
    return this.request<DossierResponse[]>(`/api/v1/application-preparation/dossiers${q}`);
  }

  async getDossier(id: string): Promise<DossierResponse> {
    return this.request<DossierResponse>(`/api/v1/application-preparation/dossiers/${encodeURIComponent(id)}`);
  }

  async exportDossier(id: string): Promise<{ status: string; dossier_id: string; export_path: string }> {
    return this.request<{ status: string; dossier_id: string; export_path: string }>(
      `/api/v1/application-preparation/dossiers/${encodeURIComponent(id)}/export`,
      { method: 'POST' }
    );
  }

  async evaluateReadiness(intentId: string): Promise<ReadinessEvaluationResponse> {
    return this.request<ReadinessEvaluationResponse>(
      `/api/v1/application-preparation/readiness/${encodeURIComponent(intentId)}/evaluate`,
      { method: 'POST' }
    );
  }

  async createWorkflowPlan(intentId: string, dossierId: string): Promise<WorkflowPlanResponse> {
    return this.request<WorkflowPlanResponse>(
      `/api/v1/application-preparation/plans?intent_id=${encodeURIComponent(intentId)}&dossier_id=${encodeURIComponent(dossierId)}`,
      { method: 'POST' }
    );
  }

  async getWorkflowPlan(planId: string): Promise<WorkflowPlanResponse> {
    return this.request<WorkflowPlanResponse>(`/api/v1/application-preparation/plans/${encodeURIComponent(planId)}`);
  }

  async executeLocalPlan(planId: string): Promise<WorkflowPlanResponse> {
    return this.request<WorkflowPlanResponse>(
      `/api/v1/application-preparation/plans/${encodeURIComponent(planId)}/execute-local`,
      { method: 'POST' }
    );
  }

  async listPreparationApprovals(params: { intent_id?: string; status?: string } = {}): Promise<ApprovalRequirementResponse[]> {
    const q = new URLSearchParams();
    if (params.intent_id) q.append('intent_id', params.intent_id);
    if (params.status) q.append('status', params.status);
    return this.request<ApprovalRequirementResponse[]>(`/api/v1/application-preparation/approvals?${q.toString()}`);
  }

  async recordPreparationApprovalDecision(approvalId: string, req: ApprovalDecisionRequest): Promise<ApprovalRequirementResponse> {
    return this.request<ApprovalRequirementResponse>(
      `/api/v1/application-preparation/approvals/${encodeURIComponent(approvalId)}/decision`,
      {
        method: 'POST',
        body: JSON.stringify(req),
      }
    );
  }

  async revokeAuthorization(intentId: string, reason: string): Promise<{ status: string; intent_id: string; revoked_count: number }> {
    return this.request<{ status: string; intent_id: string; revoked_count: number }>(
      `/api/v1/application-preparation/approvals/${encodeURIComponent(intentId)}/revoke?reason=${encodeURIComponent(reason)}`,
      { method: 'POST' }
    );
  }

  async listPreparationTasks(intentId?: string): Promise<PreparationTaskResponse[]> {
    const q = intentId ? `?intent_id=${encodeURIComponent(intentId)}` : '';
    return this.request<PreparationTaskResponse[]>(`/api/v1/application-preparation/tasks${q}`);
  }

  async getTaskCheckpoints(taskId: string): Promise<PreparationCheckpointResponse[]> {
    return this.request<PreparationCheckpointResponse[]>(
      `/api/v1/application-preparation/tasks/${encodeURIComponent(taskId)}/checkpoints`
    );
  }

  async getPreparationSettings(): Promise<PreparationSettingsConfig> {
    return this.request<PreparationSettingsConfig>('/api/v1/application-preparation/settings');
  }

  async updatePreparationSettings(settings: PreparationSettingsConfig): Promise<PreparationSettingsConfig> {
    return this.request<PreparationSettingsConfig>('/api/v1/application-preparation/settings', {
      method: 'PUT',
      body: JSON.stringify(settings),
    });
  }

  // ---------------------------------------------------------------------------
  // Stage 32: Intelligent Application Form Understanding & Mapping
  // ---------------------------------------------------------------------------

  async getFormIntelligenceStatus(): Promise<FormOverviewStats> {
    return this.request<FormOverviewStats>('/api/v1/application-forms/status');
  }

  async listApplicationPortals(): Promise<PortalAdapterDescriptor[]> {
    return this.request<PortalAdapterDescriptor[]>('/api/v1/application-forms/portals');
  }

  async listFormPortalSessions(): Promise<Array<Record<string, unknown>>> {
    return this.request<Array<Record<string, unknown>>>('/api/v1/application-forms/sessions');
  }

  async inspectApplicationForm(intentId: string, req: FormInspectRequest): Promise<FormInspectionSummary> {
    return this.request<FormInspectionSummary>(
      `/api/v1/application-forms/intents/${encodeURIComponent(intentId)}/inspect`,
      {
        method: 'POST',
        body: JSON.stringify(req),
      }
    );
  }

  async listFormInspections(intentId?: string): Promise<FormInspectionSummary[]> {
    const q = intentId ? `?intent_id=${encodeURIComponent(intentId)}` : '';
    return this.request<FormInspectionSummary[]>(`/api/v1/application-forms/inspections${q}`);
  }

  async getFormInspection(inspectionId: string): Promise<FormInspectionSummary> {
    return this.request<FormInspectionSummary>(
      `/api/v1/application-forms/inspections/${encodeURIComponent(inspectionId)}`
    );
  }

  async cancelFormInspection(inspectionId: string, reason = 'Cancelled by user'): Promise<FormInspectionSummary> {
    return this.request<FormInspectionSummary>(
      `/api/v1/application-forms/inspections/${encodeURIComponent(inspectionId)}/cancel?reason=${encodeURIComponent(reason)}`,
      { method: 'POST' }
    );
  }

  async resumeFormInspection(inspectionId: string): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-forms/inspections/${encodeURIComponent(inspectionId)}/resume`,
      { method: 'POST' }
    );
  }

  async listFormCheckpoints(inspectionId: string): Promise<Array<Record<string, unknown>>> {
    return this.request<Array<Record<string, unknown>>>(
      `/api/v1/application-forms/inspections/${encodeURIComponent(inspectionId)}/checkpoints`
    );
  }

  async listFormEvents(inspectionId: string): Promise<Array<Record<string, unknown>>> {
    return this.request<Array<Record<string, unknown>>>(
      `/api/v1/application-forms/inspections/${encodeURIComponent(inspectionId)}/events`
    );
  }

  async getFormSnapshot(formId: string): Promise<FormSnapshotData> {
    return this.request<FormSnapshotData>(`/api/v1/application-forms/forms/${encodeURIComponent(formId)}`);
  }

  async getFormNavigation(formId: string): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-forms/forms/${encodeURIComponent(formId)}/navigation`
    );
  }

  async getFormFieldDetail(fieldId: string): Promise<FormFieldItem> {
    return this.request<FormFieldItem>(`/api/v1/application-forms/fields/${encodeURIComponent(fieldId)}`);
  }

  async getFormMappings(formId: string): Promise<FormFieldMappingItem[]> {
    return this.request<FormFieldMappingItem[]>(
      `/api/v1/application-forms/forms/${encodeURIComponent(formId)}/mappings`
    );
  }

  async reviewFormMapping(
    mappingId: string,
    payload: {
      decision: string;
      corrected_selected_option_label?: string;
      corrected_selected_option_value?: string;
      notes?: string;
    }
  ): Promise<FormFieldMappingItem> {
    return this.request<FormFieldMappingItem>(
      `/api/v1/application-forms/mappings/${encodeURIComponent(mappingId)}/review`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    );
  }

  async getFormMissingInformation(formId: string): Promise<FormMissingInfoItem[]> {
    return this.request<FormMissingInfoItem[]>(
      `/api/v1/application-forms/forms/${encodeURIComponent(formId)}/missing-information`
    );
  }

  async getFormSensitiveQuestions(formId: string): Promise<FormSensitiveQuestionItem[]> {
    return this.request<FormSensitiveQuestionItem[]>(
      `/api/v1/application-forms/forms/${encodeURIComponent(formId)}/sensitive-questions`
    );
  }

  async getFormMappingConflicts(formId: string): Promise<FormMappingConflictItem[]> {
    return this.request<FormMappingConflictItem[]>(
      `/api/v1/application-forms/forms/${encodeURIComponent(formId)}/conflicts`
    );
  }

  async getFormReadinessReport(formId: string): Promise<FormReadinessReportData | null> {
    return this.request<FormReadinessReportData | null>(
      `/api/v1/application-forms/forms/${encodeURIComponent(formId)}/readiness`
    );
  }

  async getFormReviewQueue(status?: string): Promise<FormReviewQueueItem[]> {
    const q = status ? `?status=${encodeURIComponent(status)}` : '';
    return this.request<FormReviewQueueItem[]>(`/api/v1/application-forms/review-queue${q}`);
  }

  async getFormDiagnostics(): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('/api/v1/application-forms/diagnostics');
  }

  async getFormIntelligenceSettings(): Promise<FormIntelligenceSettingsData> {
    return this.request<FormIntelligenceSettingsData>('/api/v1/application-forms/settings');
  }

  async updateFormIntelligenceSettings(
    settings: FormIntelligenceSettingsData
  ): Promise<FormIntelligenceSettingsData> {
    return this.request<FormIntelligenceSettingsData>('/api/v1/application-forms/settings', {
      method: 'PUT',
      body: JSON.stringify(settings),
    });
  }

  // -------------------------------------------------------------------------
  // Stage 33: Autonomous Application Form Completion & Pre-Submission API
  // -------------------------------------------------------------------------

  async getCompletionStatus(): Promise<CompletionOverviewStats> {
    return this.request<CompletionOverviewStats>('/api/v1/application-completion/status');
  }

  async listCompletionSessions(
    intentId?: string,
    state?: string
  ): Promise<CompletionSessionItem[]> {
    const params = new URLSearchParams();
    if (intentId) params.set('intent_id', intentId);
    if (state) params.set('state', state);
    const q = params.toString() ? `?${params.toString()}` : '';
    return this.request<CompletionSessionItem[]>(`/api/v1/application-completion/sessions${q}`);
  }

  async createCompletionSession(
    payload: CompletionSessionCreatePayload
  ): Promise<CompletionSessionItem> {
    return this.request<CompletionSessionItem>('/api/v1/application-completion/sessions', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async getCompletionSession(sessionId: string): Promise<CompletionSessionItem> {
    return this.request<CompletionSessionItem>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}`
    );
  }

  async startCompletionSession(
    sessionId: string,
    options?: { allow_intermediate_navigation?: boolean; allow_draft_save?: boolean }
  ): Promise<CompletionSessionItem> {
    return this.request<CompletionSessionItem>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/start`,
      {
        method: 'POST',
        body: JSON.stringify(options || {}),
      }
    );
  }

  async pauseCompletionSession(sessionId: string, reason = 'Paused by user'): Promise<CompletionSessionItem> {
    return this.request<CompletionSessionItem>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/pause`,
      {
        method: 'POST',
        body: JSON.stringify({ reason }),
      }
    );
  }

  async resumeCompletionSession(
    sessionId: string,
    userTakeoverCompleted = false
  ): Promise<CompletionSessionItem> {
    return this.request<CompletionSessionItem>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/resume`,
      {
        method: 'POST',
        body: JSON.stringify({ user_takeover_completed: userTakeoverCompleted }),
      }
    );
  }

  async cancelCompletionSession(sessionId: string, reason = 'Cancelled by user'): Promise<CompletionSessionItem> {
    return this.request<CompletionSessionItem>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/cancel`,
      {
        method: 'POST',
        body: JSON.stringify({ reason }),
      }
    );
  }

  async revalidateCompletionSession(sessionId: string): Promise<PreSubmissionReportData> {
    return this.request<PreSubmissionReportData>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/revalidate`,
      { method: 'POST', body: JSON.stringify({}) }
    );
  }

  async getCompletionFields(sessionId: string): Promise<CompletionFieldActionItem[]> {
    return this.request<CompletionFieldActionItem[]>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/fields`
    );
  }

  async getCompletionAttachments(sessionId: string): Promise<DocumentAttachmentRecordItem[]> {
    return this.request<DocumentAttachmentRecordItem[]>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/attachments`
    );
  }

  async getCompletionValidation(sessionId: string): Promise<CompletionValidationErrorItem[]> {
    return this.request<CompletionValidationErrorItem[]>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/validation`
    );
  }

  async getCompletionCheckpoints(sessionId: string): Promise<CompletionCheckpointItem[]> {
    return this.request<CompletionCheckpointItem[]>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/checkpoints`
    );
  }

  async getCompletionHistory(sessionId: string): Promise<Array<Record<string, unknown>>> {
    return this.request<Array<Record<string, unknown>>>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/history`
    );
  }

  async getCompletionSideEffects(sessionId: string): Promise<SideEffectLedgerItem[]> {
    return this.request<SideEffectLedgerItem[]>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/side-effects`
    );
  }

  async getCompletionPreSubmission(sessionId: string): Promise<PreSubmissionReportData | null> {
    return this.request<PreSubmissionReportData | null>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/pre-submission`
    );
  }

  async verifyCompletionSession(sessionId: string): Promise<PreSubmissionReportData> {
    return this.request<PreSubmissionReportData>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/verify`,
      { method: 'POST' }
    );
  }

  async prepareStage34Handoff(sessionId: string): Promise<Stage34HandoffContractData> {
    return this.request<Stage34HandoffContractData>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/prepare-handoff`,
      { method: 'POST' }
    );
  }

  async getCompletionSensitiveApprovals(sessionId: string): Promise<Array<Record<string, unknown>>> {
    return this.request<Array<Record<string, unknown>>>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/sensitive-approvals`
    );
  }

  async getCompletionConditionalBranches(sessionId: string): Promise<Array<Record<string, unknown>>> {
    return this.request<Array<Record<string, unknown>>>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/conditional-branches`
    );
  }

  async getCompletionNavigationHistory(sessionId: string): Promise<Array<Record<string, unknown>>> {
    return this.request<Array<Record<string, unknown>>>(
      `/api/v1/application-completion/sessions/${encodeURIComponent(sessionId)}/navigation`
    );
  }

  async listCompletionReviewQueue(status?: string): Promise<CompletionReviewItem[]> {
    const q = status ? `?status_filter=${encodeURIComponent(status)}` : '';
    return this.request<CompletionReviewItem[]>(`/api/v1/application-completion/review-queue${q}`);
  }

  async resolveCompletionReview(
    reviewId: string,
    payload: { decision: string; approved_value?: string; notes?: string }
  ): Promise<CompletionReviewItem> {
    return this.request<CompletionReviewItem>(
      `/api/v1/application-completion/reviews/${encodeURIComponent(reviewId)}/resolve`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    );
  }

  async getCompletionDiagnostics(): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('/api/v1/application-completion/diagnostics');
  }

  async getCompletionSettings(): Promise<CompletionSettingsData> {
    return this.request<CompletionSettingsData>('/api/v1/application-completion/settings');
  }

  async updateCompletionSettings(
    settings: CompletionSettingsData
  ): Promise<CompletionSettingsData> {
    return this.request<CompletionSettingsData>('/api/v1/application-completion/settings', {
      method: 'PUT',
      body: JSON.stringify(settings),
    });
  }

  // -------------------------------------------------------------------------
  // Stage 34: Authorized Autonomous Job Application Submission Engine
  // -------------------------------------------------------------------------

  async getSubmissionStatus(): Promise<SubmissionOverviewStats> {
    return this.request<SubmissionOverviewStats>('/api/v1/application-submission/status');
  }

  async listSubmissionIntents(params?: {
    applicant_profile_id?: string;
    state?: string;
  }): Promise<SubmissionIntentItem[]> {
    const sp = new URLSearchParams();
    if (params?.applicant_profile_id) sp.set('applicant_profile_id', params.applicant_profile_id);
    if (params?.state) sp.set('state', params.state);
    const q = sp.toString() ? `?${sp.toString()}` : '';
    return this.request<SubmissionIntentItem[]>(`/api/v1/application-submission/intents${q}`);
  }

  async createSubmissionIntent(payload: SubmissionIntentCreatePayload): Promise<SubmissionIntentItem> {
    return this.request<SubmissionIntentItem>('/api/v1/application-submission/intents', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async getSubmissionIntent(intentId: string): Promise<SubmissionIntentItem> {
    return this.request<SubmissionIntentItem>(
      `/api/v1/application-submission/intents/${encodeURIComponent(intentId)}`
    );
  }

  async runSubmissionPreflight(
    intentId: string,
    payload?: { grant_refs?: string[]; revalidate_live_dom?: boolean; check_job_status?: boolean }
  ): Promise<SubmissionPreflightReportData> {
    return this.request<SubmissionPreflightReportData>(
      `/api/v1/application-submission/intents/${encodeURIComponent(intentId)}/preflight`,
      {
        method: 'POST',
        body: JSON.stringify(payload || {}),
      }
    );
  }

  async getLatestSubmissionPreflight(intentId: string): Promise<SubmissionPreflightReportData> {
    return this.request<SubmissionPreflightReportData>(
      `/api/v1/application-submission/intents/${encodeURIComponent(intentId)}/preflight`
    );
  }

  async getSubmissionAuthorization(
    intentId: string,
    grantRef?: string
  ): Promise<SubmissionAuthorizationStatusData> {
    const q = grantRef ? `?grant_ref=${encodeURIComponent(grantRef)}` : '';
    return this.request<SubmissionAuthorizationStatusData>(
      `/api/v1/application-submission/intents/${encodeURIComponent(intentId)}/authorization${q}`
    );
  }

  async requestSubmissionApproval(
    intentId: string,
    payload?: { scope_notes?: string; expires_hours?: number }
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-submission/intents/${encodeURIComponent(intentId)}/request-approval`,
      {
        method: 'POST',
        body: JSON.stringify(payload || {}),
      }
    );
  }

  async listSubmissionApprovals(status?: string): Promise<SubmissionApprovalItem[]> {
    const q = status ? `?status=${encodeURIComponent(status)}` : '';
    return this.request<SubmissionApprovalItem[]>(`/api/v1/application-submission/approvals${q}`);
  }

  async decideSubmissionApproval(
    approvalId: string,
    payload: { decision: 'approved' | 'rejected' | 'revoked'; notes?: string }
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-submission/approvals/${encodeURIComponent(approvalId)}/decide`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    );
  }

  async executeSubmission(
    intentId: string,
    payload?: {
      grant_refs?: string[];
      preferred_method?: string;
      override_html_fixture?: string;
      target_submit_selector?: string;
    }
  ): Promise<SubmissionAttemptItem> {
    return this.request<SubmissionAttemptItem>(
      `/api/v1/application-submission/intents/${encodeURIComponent(intentId)}/execute`,
      {
        method: 'POST',
        body: JSON.stringify(payload || {}),
      }
    );
  }

  async pauseSubmission(intentId: string): Promise<SubmissionIntentItem> {
    return this.request<SubmissionIntentItem>(
      `/api/v1/application-submission/intents/${encodeURIComponent(intentId)}/pause`,
      { method: 'POST' }
    );
  }

  async cancelSubmission(intentId: string): Promise<SubmissionIntentItem> {
    return this.request<SubmissionIntentItem>(
      `/api/v1/application-submission/intents/${encodeURIComponent(intentId)}/cancel`,
      { method: 'POST' }
    );
  }

  async listSubmissionAttempts(intentId?: string): Promise<SubmissionAttemptItem[]> {
    const q = intentId ? `?submission_intent_id=${encodeURIComponent(intentId)}` : '';
    return this.request<SubmissionAttemptItem[]>(`/api/v1/application-submission/attempts${q}`);
  }

  async getSubmissionAttemptDetail(attemptId: string): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-submission/attempts/${encodeURIComponent(attemptId)}`
    );
  }

  async listSubmissionReceipts(): Promise<SubmissionReceiptItem[]> {
    return this.request<SubmissionReceiptItem[]>('/api/v1/application-submission/receipts');
  }

  async getSubmissionReceipt(intentId: string): Promise<SubmissionReceiptItem> {
    return this.request<SubmissionReceiptItem>(
      `/api/v1/application-submission/intents/${encodeURIComponent(intentId)}/receipt`
    );
  }

  async listReconciliationCases(onlyUnresolved?: boolean): Promise<ReconciliationCaseItem[]> {
    const q = onlyUnresolved ? '?only_unresolved=true' : '';
    return this.request<ReconciliationCaseItem[]>(
      `/api/v1/application-submission/reconciliation-cases${q}`
    );
  }

  async runReconciliationCheck(
    caseId: string,
    payload: {
      portal_dashboard_html?: string;
      manual_outcome?: string;
      manual_confirmation_id?: string;
      notes?: string;
    }
  ): Promise<ReconciliationCaseItem> {
    return this.request<ReconciliationCaseItem>(
      `/api/v1/application-submission/reconciliation-cases/${encodeURIComponent(caseId)}/check`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    );
  }

  async recordManualSubmission(
    intentId: string,
    payload: { confirmation_text: string; confirmation_id?: string; observed_url?: string }
  ): Promise<SubmissionAttemptItem> {
    return this.request<SubmissionAttemptItem>(
      `/api/v1/application-submission/intents/${encodeURIComponent(intentId)}/manual-record`,
      {
        method: 'POST',
        body: JSON.stringify(payload),
      }
    );
  }

  async listDuplicateChecks(): Promise<DuplicateCheckItem[]> {
    return this.request<DuplicateCheckItem[]>('/api/v1/application-submission/duplicates');
  }

  async getSubmissionBudgets(): Promise<SubmissionBudgetSnapshotData> {
    return this.request<SubmissionBudgetSnapshotData>('/api/v1/application-submission/budgets');
  }

  async getSubmissionSettings(): Promise<SubmissionSettingsData> {
    return this.request<SubmissionSettingsData>('/api/v1/application-submission/settings');
  }

  async updateSubmissionSettings(settings: SubmissionSettingsData): Promise<SubmissionSettingsData> {
    return this.request<SubmissionSettingsData>('/api/v1/application-submission/settings', {
      method: 'PUT',
      body: JSON.stringify(settings),
    });
  }

  async getSubmissionDiagnostics(): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('/api/v1/application-submission/diagnostics');
  }

  // Stage 35: Application Tracking, Pipeline, Outcomes & Analytics
  async getTrackingOverview(profileId?: string): Promise<TrackingAnalyticsOverviewData> {
    const q = profileId ? `?applicant_profile_id=${encodeURIComponent(profileId)}` : '';
    return this.request<TrackingAnalyticsOverviewData>(`/api/v1/application-tracking/overview${q}`);
  }

  async listTrackingRecords(params?: {
    search?: string;
    employer_stage?: string;
    application_outcome?: string;
    operational_state?: string;
    limit?: number;
  }): Promise<TrackingListResponseData> {
    const sp = new URLSearchParams();
    if (params?.search) sp.set('search', params.search);
    if (params?.employer_stage) sp.set('employer_stage', params.employer_stage);
    if (params?.application_outcome) sp.set('application_outcome', params.application_outcome);
    if (params?.operational_state) sp.set('operational_state', params.operational_state);
    if (params?.limit) sp.set('limit', String(params.limit));
    const q = sp.toString() ? `?${sp.toString()}` : '';
    return this.request<TrackingListResponseData>(`/api/v1/application-tracking/records${q}`);
  }

  async createManualTrackingRecord(payload: {
    employer_name: string;
    job_title: string;
    employer_stage?: string;
    application_outcome?: string;
    source_platform?: string;
    notes?: string;
  }): Promise<TrackingRecordItem> {
    return this.request<TrackingRecordItem>('/api/v1/application-tracking/records', {
      method: 'POST',
      body: JSON.stringify(payload),
    });
  }

  async syncStage34ToTracking(): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('/api/v1/application-tracking/records/sync-stage34', {
      method: 'POST',
    });
  }

  async getTrackingRecordDetail(recordId: string): Promise<TrackingDetailData> {
    return this.request<TrackingDetailData>(
      `/api/v1/application-tracking/records/${encodeURIComponent(recordId)}`
    );
  }

  async updateTrackingStatusManual(
    recordId: string,
    payload: { employer_stage?: string; application_outcome?: string; reason: string }
  ): Promise<TrackingRecordItem> {
    return this.request<TrackingRecordItem>(
      `/api/v1/application-tracking/records/${encodeURIComponent(recordId)}/status`,
      { method: 'PATCH', body: JSON.stringify(payload) }
    );
  }

  async resolveTrackingConflict(
    recordId: string,
    payload: { chosen_employer_stage: string; chosen_outcome?: string; reason: string }
  ): Promise<TrackingRecordItem> {
    return this.request<TrackingRecordItem>(
      `/api/v1/application-tracking/records/${encodeURIComponent(recordId)}/resolve-conflict`,
      { method: 'POST', body: JSON.stringify(payload) }
    );
  }

  async rebuildTrackingProjection(recordId: string): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/records/${encodeURIComponent(recordId)}/rebuild-projection`,
      { method: 'POST' }
    );
  }

  async checkPortalStatuses(recordIds?: string[]): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('/api/v1/application-tracking/portals/check', {
      method: 'POST',
      body: JSON.stringify({ tracking_record_ids: recordIds }),
    });
  }

  async recordTrackingEmployerResponse(
    recordId: string,
    payload: { response_type: string; summary: string }
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/records/${encodeURIComponent(recordId)}/responses`,
      { method: 'POST', body: JSON.stringify(payload) }
    );
  }

  async recordTrackingAssessment(
    recordId: string,
    payload: { title: string; due_at?: string }
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/records/${encodeURIComponent(recordId)}/assessments`,
      { method: 'POST', body: JSON.stringify(payload) }
    );
  }

  async recordTrackingInterview(
    recordId: string,
    payload: { title: string; round_type: string; round_number: number }
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/records/${encodeURIComponent(recordId)}/interviews`,
      { method: 'POST', body: JSON.stringify(payload) }
    );
  }

  async recordTrackingOffer(
    recordId: string,
    payload: { base_salary?: number; currency: string; notes?: string }
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/records/${encodeURIComponent(recordId)}/offers`,
      { method: 'POST', body: JSON.stringify(payload) }
    );
  }

  async decideTrackingOffer(
    recordId: string,
    offerId: string,
    decision: string
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/records/${encodeURIComponent(recordId)}/offers/${encodeURIComponent(offerId)}/decide`,
      { method: 'POST', body: JSON.stringify({ decision }) }
    );
  }

  async withdrawTrackedApplication(
    recordId: string,
    payload: { reason_code: string; reason_detail?: string }
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/records/${encodeURIComponent(recordId)}/withdraw`,
      { method: 'POST', body: JSON.stringify(payload) }
    );
  }

  async addTrackingNote(recordId: string, content: string): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/records/${encodeURIComponent(recordId)}/notes`,
      { method: 'POST', body: JSON.stringify({ content }) }
    );
  }

  async previewTrackingImport(
    sourceFormat: 'csv' | 'json',
    content: string
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('/api/v1/application-tracking/imports/preview', {
      method: 'POST',
      body: JSON.stringify({ source_format: sourceFormat, content }),
    });
  }

  async confirmTrackingImport(batchId: string): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/imports/${encodeURIComponent(batchId)}/confirm`,
      { method: 'POST', body: JSON.stringify({}) }
    );
  }

  async scanTrackingDuplicates(): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('/api/v1/application-tracking/duplicates/scan', {
      method: 'POST',
    });
  }

  async listTrackingDuplicates(): Promise<TrackingDuplicateItem[]> {
    return this.request<TrackingDuplicateItem[]>('/api/v1/application-tracking/duplicates');
  }

  async resolveTrackingDuplicate(
    relationshipId: string,
    action: string
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/duplicates/${encodeURIComponent(relationshipId)}/resolve`,
      { method: 'POST', body: JSON.stringify({ action }) }
    );
  }

  async listTrackingAttention(): Promise<TrackingAttentionItem[]> {
    return this.request<TrackingAttentionItem[]>('/api/v1/application-tracking/attention');
  }

  async resolveTrackingAttention(itemId: string): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/attention/${encodeURIComponent(itemId)}/resolve`,
      { method: 'POST' }
    );
  }

  async listTrackingFollowUps(): Promise<TrackingFollowUpItem[]> {
    return this.request<TrackingFollowUpItem[]>('/api/v1/application-tracking/follow-ups');
  }

  async requestTrackingFollowUp(recordId: string): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/records/${encodeURIComponent(recordId)}/follow-up`,
      { method: 'POST' }
    );
  }

  async applyTrackingFollowUpAction(
    followUpId: string,
    action: string
  ): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/follow-ups/${encodeURIComponent(followUpId)}/action`,
      { method: 'POST', body: JSON.stringify({ action }) }
    );
  }

  async getTrackingAnalyticsFunnel(): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('/api/v1/application-tracking/analytics/funnel');
  }

  async getTrackingAnalyticsCohorts(): Promise<Array<Record<string, unknown>>> {
    return this.request<Array<Record<string, unknown>>>('/api/v1/application-tracking/analytics/cohorts');
  }

  async getTrackingAnalyticsDimension(dimension: string): Promise<Array<Record<string, unknown>>> {
    return this.request<Array<Record<string, unknown>>>(
      `/api/v1/application-tracking/analytics/dimension/${encodeURIComponent(dimension)}`
    );
  }

  async getTrackingAgentProductivity(): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      '/api/v1/application-tracking/analytics/agent-productivity'
    );
  }

  async getTrackingAging(): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('/api/v1/application-tracking/analytics/aging');
  }

  async exportTrackingAnalytics(format: 'json' | 'csv'): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>(
      `/api/v1/application-tracking/analytics/export?format=${format}`
    );
  }

  async getTrackingSettings(): Promise<TrackingSettingsData> {
    return this.request<TrackingSettingsData>('/api/v1/application-tracking/settings');
  }

  async updateTrackingSettings(settings: TrackingSettingsData): Promise<TrackingSettingsData> {
    return this.request<TrackingSettingsData>('/api/v1/application-tracking/settings', {
      method: 'PUT',
      body: JSON.stringify(settings),
    });
  }

  async getTrackingDiagnostics(): Promise<Record<string, unknown>> {
    return this.request<Record<string, unknown>>('/api/v1/application-tracking/diagnostics');
  }
}

export const apiClient = new ApiClient();
