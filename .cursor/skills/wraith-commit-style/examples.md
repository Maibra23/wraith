# Wraith Commit Style – Real Examples

Samples taken from the repository history for reference.

## Short, single-focus

- Add python-dotenv to requirements and load environment variables in main application and LLM module
- Update .env.example to include comprehensive API configuration, rate limiting settings, and secret management options for improved development and deployment flexibility.
- Remove obsolete context and results display files, streamlining project structure and focusing on core functionalities.

## Multi-area, one sentence

- Update settings to enable the 'github' plugin and add a new Bash command for xargs in local settings. These changes enhance plugin functionality and expand command options for improved development workflow.
- Refactor LLM integration by removing HuggingFace and Qwen clients, transitioning to a local LLM provider setup. Update .env.example for local model configuration and streamline API dependencies. Enhance error handling in middleware and responses, and improve analyzer functionality with better assumption handling. Revise main application startup and shutdown processes for improved logging and resource management.

## With bullet body

- Enhance CooperativeSolver and frontend components for improved user experience  
  - Added warning for scenarios with no coalition values in CooperativeSolver to guide users on input requirements.  
  - Implemented collapsible assumptions section in ExplanationPanel for better organization and user interaction.  
  - Enhanced ShapleyBreakdown component to handle cases with no coalition value data.  
  All changes aim to enhance clarity and usability across the application.

- Update model configuration and response handling  
  - Swapped primary and fallback model names in .env.example, run_backend.py, test_real_llm.py, and config.py for consistency.  
  - Enhanced response formatting in analyze.py to include the active model used in metadata.  
  - Removed deprecated test_hf.py file to streamline the backend test suite.  
  - Updated frontend components for improved accessibility and clarity in explanation sections.

## Config / tooling

- Add settings configuration and update Next.js configuration for turbopack support
- Refactor Makefile to streamline commands and enhance clarity on local LLM usage. Remove obsolete Ollama commands and update health check descriptions. Revise backend run instructions for improved usability.

## Documentation

- Enhance documentation and clarify analysis workflow  
  - Updated the claude.md documentation to provide a detailed end-to-end workflow for user interactions.  
  - Improved clarity on the roles of parsing, classification, solving, verification, and explanation within the analysis process.
