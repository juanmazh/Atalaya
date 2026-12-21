; Instalador de Atalaya para Windows (Inno Setup 6).
; Uso: iscc /DAppVersion=0.1.0 packaging\atalaya.iss
; Espera el ejecutable ya generado por PyInstaller en dist\Atalaya.
;
; Se instala por usuario (sin pedir administrador) en %LOCALAPPDATA%\Programs\Atalaya.
; Las preferencias (%LOCALAPPDATA%\Atalaya) y la clave del llavero de Windows no se
; borran al desinstalar, para no perder la configuración al actualizar.

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "Atalaya"
#define AppExe "Atalaya.exe"
#define AppUrl "https://juanmazh.dev/atalaya"

[Setup]
AppId={{8B6F3C2A-4E1D-4B7A-9C55-2F1A7D0E6B91}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=Juan Manuel Zafra Hernández
AppPublisherURL={#AppUrl}
AppSupportURL=https://github.com/juanmazh/atalaya/issues
AppUpdatesURL=https://github.com/juanmazh/atalaya/releases
DefaultDirName={autopf}\{#AppName}
DefaultGroupName={#AppName}
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
MinVersion=10.0
OutputDir=..\dist
OutputBaseFilename=Atalaya-Setup-{#AppVersion}
SetupIconFile=..\src\atalaya\assets\atalaya.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
WizardStyle=modern
WizardSmallImageFile=wizard\small-55.bmp,wizard\small-69.bmp,wizard\small-83.bmp,wizard\small-110.bmp,wizard\small-138.bmp
LicenseFile=..\LICENSE
Compression=lzma2/max
SolidCompression=yes
CloseApplications=yes
RestartApplications=no
VersionInfoVersion={#AppVersion}
VersionInfoProductName={#AppName}

[Languages]
Name: "es"; MessagesFile: "compiler:Languages\Spanish.isl"
Name: "en"; MessagesFile: "compiler:Default.isl"

[CustomMessages]
es.AutoStart=Abrir Atalaya al iniciar sesión en Windows
en.AutoStart=Open Atalaya when I sign in to Windows
es.OtherTasks=Otras opciones:
en.OtherTasks=Other options:

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"; Flags: unchecked
Name: "autostart"; Description: "{cm:AutoStart}"; GroupDescription: "{cm:OtherTasks}"; Flags: unchecked

[Files]
Source: "..\dist\Atalaya\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\LICENSE"; DestDir: "{app}"; DestName: "LICENSE.txt"; Flags: ignoreversion
Source: "THIRD-PARTY-NOTICES.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "licenses\*"; DestDir: "{app}\licenses"; Flags: ignoreversion

[InstallDelete]
; Una actualización no debe dejar DLL de una versión anterior de Qt mezcladas.
Type: filesandordirs; Name: "{app}\_internal"

[Icons]
Name: "{autoprograms}\{#AppName}"; Filename: "{app}\{#AppExe}"
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
; El mismo valor que escribe Ajustes > General, así ambos sitios ven el mismo estado.
Root: HKCU; Subkey: "Software\Microsoft\Windows\CurrentVersion\Run"; ValueType: string; ValueName: "{#AppName}"; ValueData: """{app}\{#AppExe}"""; Tasks: autostart; Flags: uninsdeletevalue

[UninstallRun]
Filename: "{cmd}"; Parameters: "/C reg delete ""HKCU\Software\Microsoft\Windows\CurrentVersion\Run"" /v {#AppName} /f"; Flags: runhidden; RunOnceId: "RemoveAutostart"

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
