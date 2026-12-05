; Inno Setup script for the Q1 Research Studio Windows installer. packaging/build.py passes the defines:
;   ISCC /DAppVersion=3.2.0 /DSourceDir=build\dist\Q1 Research Studio /DOutputDir=build\release /DOutputBase=... q1studio.iss
; Installs for the current user by default (no administrator needed); the user may choose all users instead.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef SourceDir
  #define SourceDir "..\..\build\dist\Q1 Research Studio"
#endif
#ifndef OutputDir
  #define OutputDir "..\..\build\release"
#endif
#ifndef OutputBase
  #define OutputBase "Q1-Research-Studio-setup"
#endif
#define AppName "Q1 Research Studio"
#define AppExe "Q1 Research Studio.exe"

[Setup]
AppId={{6F2C1B7E-3D4A-4E8F-9B61-2A7C5D9E0F13}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Q1 Research OS project
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
PrivilegesRequiredOverridesAllowed=dialog
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
OutputDir={#OutputDir}
OutputBaseFilename={#OutputBase}
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
UninstallDisplayIcon={app}\{#AppExe}
SetupIconFile=..\icons\ros.ico
LicenseFile={#SourceDir}\_internal\LICENSE

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#SourceDir}\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{group}\Uninstall {#AppName}"; Filename: "{uninstallexe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
