; Fleet Tauri: kill UI + backend before install/uninstall (backend locks resources/*.exe).
; Client registration: mcp-clients.nsh (vendored fleet canonical) registers the
; stdio backend in detected AI tools when the user agrees. /NOMCP skips it.
!define MCP_REG_NAME "docker-mcp"
!define MCP_REG_EXE "docker-mcp-backend.exe"
!include "${__FILEDIR__}\mcp-clients.nsh"
!macro KillFleetSidecars
  DetailPrint "Stopping fleet processes..."
  ExecWait 'taskkill /F /IM docker-mcp-backend.exe /T' $0
  ExecWait 'taskkill /F /IM docker-mcp-native.exe /T' $0
  !if "${INSTALLMODE}" == "currentUser"
    nsis_tauri_utils::KillProcessCurrentUser "docker-mcp-backend.exe"
    Pop $0
    nsis_tauri_utils::KillProcessCurrentUser "docker-mcp-native.exe"
    Pop $0
  !else
    nsis_tauri_utils::KillProcess "docker-mcp-backend.exe"
    Pop $0
    nsis_tauri_utils::KillProcess "docker-mcp-native.exe"
    Pop $0
  !endif
  Sleep 2000
!macroend

!macro NSIS_HOOK_PREINSTALL
  !insertmacro KillFleetSidecars
  ; Installers up to June 2026 put the backend here; it now lives in resources\.
  Delete "$INSTDIR\docker-mcp-backend.exe"
!macroend

!macro NSIS_HOOK_POSTINSTALL
  !insertmacro McpClientsRegister
!macroend

!macro NSIS_HOOK_PREUNINSTALL
  !insertmacro KillFleetSidecars
  !insertmacro McpClientsUnregister
!macroend
