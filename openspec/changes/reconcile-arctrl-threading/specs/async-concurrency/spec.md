# Spec Delta

## ADDED Requirements

### Requirement: arctrl may run on worker threads in-process

arctrl object construction and ARC JSON serialisation MUST be allowed on asyncio worker threads in the same OS process.
The system MUST NOT place arctrl work in a separate OS process. Mapper state that concurrent calls could overwrite MUST
stay scoped to one call.

#### Scenario: Worker-thread mapping is valid

- **WHEN** a plugin maps a dataset on an asyncio worker thread and that mapping constructs or serialises an ARC
- **THEN** that arctrl work is a supported execution path

#### Scenario: Separate processes stay out

- **WHEN** harvest work needs concurrency
- **THEN** the system MUST NOT start a separate OS process to run arctrl
