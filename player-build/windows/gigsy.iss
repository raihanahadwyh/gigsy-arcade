; Inno Setup script for the Gigsy Windows installer. Built by .github/workflows/release.yml on a version tag.
#define AppVersion GetEnv("GIGSY_VERSION")
[Setup]
AppId={{6E3D3B9A-2B7E-4A4C-9E58-6A1C3E2F9B11}
AppName=Gigsy
AppVersion={#AppVersion}
AppPublisher=Gigsy
DefaultDirName={localappdata}\Programs\Gigsy
DefaultGroupName=Gigsy
PrivilegesRequired=lowest
OutputDir=..\dist\installers
OutputBaseFilename=Gigsy-Setup-{#AppVersion}-windows
SetupIconFile=..\assets\gigsy.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
; Player data and settings live in %LOCALAPPDATA%\Gigsy, outside the install folder, so updates keep them.

[Files]
Source: "..\dist\Gigsy\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{group}\Gigsy"; Filename: "{app}\gigsy.exe"
Name: "{userdesktop}\Gigsy"; Filename: "{app}\gigsy.exe"; Tasks: desktopicon

[Tasks]
Name: "desktopicon"; Description: "Create a desktop shortcut"; Flags: unchecked

[Run]
Filename: "{app}\gigsy.exe"; Description: "Start Gigsy now"; Flags: nowait postinstall skipifsilent
