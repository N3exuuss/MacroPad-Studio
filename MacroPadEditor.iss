[Setup]
AppId={{8F3B2A1E-6C4D-4E9A-9B7F-2D1E5A8C3F01}
AppName=MacroPad Studio
AppVersion=1.1
AppPublisher=MacroPad Studio
VersionInfoDescription=MacroPad Studio Installer
DefaultDirName={localappdata}\Programs\MacroPadStudio
DefaultGroupName=MacroPad Studio
PrivilegesRequired=lowest
SetupIconFile=logo.ico
UninstallDisplayIcon={app}\MacroPadStudio.exe
OutputDir=Output
OutputBaseFilename=MacroPadStudio_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern
CloseApplications=yes

[Languages]
Name: "czech"; MessagesFile: "compiler:Languages\Czech.isl"

[Tasks]
Name: "desktopicon"; Description: "Vytvořit zástupce na ploše"; GroupDescription: "Další ikony:"

[Files]
Source: "dist\MacroPadStudio\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\MacroPad Studio"; Filename: "{app}\MacroPadStudio.exe"; IconFilename: "{app}\MacroPadStudio.exe"
Name: "{autodesktop}\MacroPad Studio"; Filename: "{app}\MacroPadStudio.exe"; IconFilename: "{app}\MacroPadStudio.exe"; Tasks: desktopicon

[Run]
Filename: "{app}\MacroPadStudio.exe"; Description: "Spustit MacroPad Studio"; Flags: nowait postinstall skipifsilent