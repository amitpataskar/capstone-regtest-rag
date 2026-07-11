# Generated Test Suite - Originator profile migration and validation

Pipeline: guardrails -> blended retrieval (60/40) -> FR -> TR -> SC -> TC (stage-resumable)

## functional_requirements  (333.0s, 1 kept / 0 dropped)
_Reasoning: The functional requirements are derived from the need to ensure that all originator profiles are correctly migrated and validated before the go-live date, as well as the accuracy of the data and the compliance with regulatory requirements._
- GAP (missing): The context does not specify the exact validation criteria for originator profiles, such as the specific checks or processes involved.
- **FR-01** All originator profiles must be loaded and validated before go-live. - All originator profiles must be loaded and validated before the go-live date to ensure correct settlement posting in CoreOne and to meet regulatory requirements.  _(cites: engagement: cutover_constraints)_

## technical_requirements  (729.1s, 6 kept / 0 dropped)
_Reasoning: Extracting relevant technical requirements from the provided context, focusing on formats, fields, batch, reconciliation, and settlement._
- GAP (missing): Specific field names or formats for originator profiles are not provided.
- GAP (missing): Details on the exact batch process for originator profile migration are not provided.
- GAP (missing): Information on the specific reconciliation process, beyond the stated criteria, is not provided.
- **TR-01** Originator profile and limit migration accuracy - All originator profiles and limits must be 100% correct and loaded before go-live.  _(cites: engagement: migration_overview)_
- **TR-02** Sanctions/AML validation - All originator profiles must be screened for sanctions and AML from day one.  _(cites: engagement: cutover_constraints)_
- **TR-03** Originator profile validation criteria - An originator cannot be activated without a valid Company ID, name, at least one authorised SEC code, and a settlement account.  _(cites: engagement: originator_profile_spec)_
- **TR-04** SEC code validation - Entries with an SEC code not on the authorised list are rejected with reason `UNAUTH-SEC`.  _(cites: engagement: originator_profile_spec)_
- **TR-05** Originator profile migration format - Originator profiles and limits are migrated from CCB's PaymentCenter and branch-maintained spreadsheets to MNB's ACH-Hub.  _(cites: engagement: migration_overview)_
- **TR-06** Reconciliation requirements - Reconciliation must include submitted vs settled, and processed vs screened transactions.  _(cites: engagement: migration_overview)_

## scenarios[FR-01]  (280.7s, 1 kept / 0 dropped)
_Reasoning: The requirement [FR-01] mandates that all originator profiles must be loaded and validated before the go-live date to ensure correct settlement posting in CoreOne and to meet regulatory requirements. The grounding context provides details on the necessary steps and constraints for this requirement, including the need for 100% validation of originator profiles before go-live._
- GAP (missing): No specific details on the validation process or criteria for originator profiles.
- **SC-FR-01-01** All originator profiles are loaded and validated before go-live - This scenario verifies that all originator profiles are loaded and validated before the go-live date to ensure correct settlement posting in CoreOne and to meet regulatory requirements.  _(cites: engagement: cutover_constraints)_

## scenarios[TR-01]  (278.7s, 1 kept / 0 dropped)
_Reasoning: The requirement TR-01 mandates that all originator profiles and limits must be 100% correct and loaded before go-live. This is supported by multiple sources, including engagement documents and regulatory requirements._
- GAP (missing): No specific validation process or criteria are provided for the 100% correctness of originator profiles and limits.
- **SC-TR-01-01** 100% Correct Originator Profiles and Limits Loaded Before Go-Live - Verify that all originator profiles and limits are 100% correct and loaded before the go-live date to ensure smooth operation.  _(cites: engagement: cutover_constraints; engagement: migration_overview)_

## cases[SC-FR-01-01]  (667.1s, 3 kept / 0 dropped)
_Reasoning: The task is to derive test cases for the scenario where all originator profiles are loaded and validated before go-live. The context provides details on the requirements, constraints, and specifications related to originator profiles, ACH-Hub, and regulatory compliance._
- GAP (missing): The context does not specify the exact validation process or criteria for the originator profiles.
- GAP (missing): The context does not provide specific details on the consequences of failing to load and validate originator profiles before go-live.
- **TC-SC-FR-01-01-01** [happy] All originator profiles are loaded and validated before go-live (happy path) - All originator profiles are loaded and validated before go-live, meeting the requirement for correct settlement posting in CoreOne and regulatory compliance.  _(cites: engagement: originator_profile_spec; engagement: cutover_constraints)_
- **TC-SC-FR-01-01-02** [unhappy] Validation fails for an originator profile (unhappy path) - The originator profile is not loaded and validated before go-live, failing to meet the requirement for correct settlement posting in CoreOne and regulatory compliance.  _(cites: engagement: originator_profile_spec; engagement: cutover_constraints)_
- **TC-SC-FR-01-01-03** [edge] Loading originator profiles on the go-live day (edge path) - The system does not allow the loading of originator profiles on the go-live day, ensuring all profiles are loaded and validated before go-live.  _(cites: engagement: cutover_constraints)_

## cases[SC-TR-01-01]  (478.5s, 3 kept / 0 dropped)
_Reasoning: Extract relevant facts, check for gaps, derive test cases, and cite sources._
- GAP (missing): No specific citation for the validation process of originator profiles and limits.
- GAP (missing): No specific citation for the rollback testing process.
- GAP (missing): No specific citation for the reconciliation process.
- **TC-SC-TR-01-01-01** [happy] All originator profiles and limits are 100% correct and loaded before go-live. - All originator profiles and limits are 100% correct and loaded before go-live.  _(cites: engagement: cutover_constraints)_
- **TC-SC-TR-01-01-02** [unhappy] Originator profiles and limits are not 100% correct and loaded before go-live. - Verification fails, as profiles and limits are not correct or loaded.  _(cites: engagement: cutover_constraints)_
- **TC-SC-TR-01-01-03** [edge] Edge case: Originator profile with a daily limit of $200,000 for a small-business originator. - The daily limit is set to $200,000 for the small-business originator.  _(cites: engagement: limits_exposure_spec)_

Track mix: {'functional': 5, 'technical': 10}