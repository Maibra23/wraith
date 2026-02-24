@echo off
REM =============================================================================
REM Wraith Backend Startup Script (Hybrid Architecture)
REM =============================================================================
REM Simple batch wrapper to run the PowerShell script
REM =============================================================================

powershell -ExecutionPolicy Bypass -File "%~dp0start-backend.ps1"
