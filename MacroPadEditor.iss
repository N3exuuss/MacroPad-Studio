[Setup]
AppName=MacroPad Studio
AppVersion=1.0
DefaultDirName={localappdata}\Programs\MacroPadStudio
DefaultGroupName=MacroPad Studio
PrivilegesRequired=lowest
SetupIconFile=logo.ico
UninstallDisplayIcon={app}\MacroPadEditor.exe
OutputDir=Output
OutputBaseFilename=MacroPadStudio_Setup
Compression=lzma2
SolidCompression=yes
WizardStyle=modern

[Languages]
Name: "czech"; MessagesFile: "compiler:Languages\Czech.isl"

[Tasks]
Name: "desktopicon"; Description: "Vytvořit zástupce na ploše"; GroupDescription: "Další ikony:"; Flags: checked

[Files]
Source: "dist\MacroPadEditor\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs

[Icons]
Name: "{group}\MacroPad Studio"; Filename: "{app}\MacroPadEditor.exe"; IconFilename: "{app}\_internal\logo.ico"
Name: "{autodesktop}\MacroPad Studio"; Filename: "{app}\MacroPadEditor.exe"; IconFilename: "{app}\_internal\logo.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\MacroPadEditor.exe"; Description: "Spustit MacroPad Studio"; Flags: nowait postinstall skipifsilent