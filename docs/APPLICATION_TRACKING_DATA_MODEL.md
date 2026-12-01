# Application Tracking Data Model (Stage 35)

All 30 Stage 35 ORM models are defined in [models.py](file:///e:/proooo/AUTO%20JOB/services/api/app/db/models.py#L4890-L5458) and automatically created via SQLite WAL migrations:

- Core & Versioning: `RecruitmentApplicationTrackingRecordModel`, `TrackingVersionModel`, `TrackingSubmissionLinkModel`
- Event Sourcing: `TrackingEventModel`, `TrackingEventCorrectionModel`, `TrackingProjectionModel`, `TrackingStageHistoryModel`
- Portal Monitoring: `TrackingStatusObservationModel`, `TrackingSourceHealthModel`
- Lifecycle Outcomes: `TrackingEmployerResponseModel`, `TrackingAssessmentModel`, `TrackingInterviewRoundModel`, `TrackingOfferModel`, `TrackingWithdrawalModel`
- Imports & Duplicates: `TrackingImportBatchModel`, `TrackingImportRowModel`, `TrackingDuplicateRelationshipModel`, `TrackingAliasModel`
- Organization & Queues: `TrackingNoteModel`, `TrackingTagModel`, `TrackingTagLinkModel`, `TrackingAttentionItemModel`, `TrackingFollowUpRuleModel`, `TrackingFollowUpQueueModel`, `TrackingReminderModel`, `TrackingNotificationDedupModel`
- Reliability & Settings: `TrackingDataQualityIssueModel`, `TrackingWorkerCheckpointModel`, `TrackingAuditEventModel`, `TrackingSettingsModel`
