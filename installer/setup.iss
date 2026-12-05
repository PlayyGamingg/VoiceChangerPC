#define AppName "Voice Changer"
#define AppVersion "1.0"

[Setup]
AppName={#AppName}
AppVersion={#AppVersion}
DefaultDirName={autopf}\VoiceChanger
DefaultGroupName=Voice Changer
OutputDir=..\output
OutputBaseFilename=VoiceChanger_Setup
PrivilegesRequired=admin
Compression=lzma
SolidCompression=yes
WizardStyle=modern

[Files]
Source: "..\dist\VoiceChanger.exe"; DestDir: "{app}"; Flags: ignoreversion
Source: "install_vbcable.ps1"; DestDir: "{tmp}"; Flags: deleteafterinstall

[Icons]
Name: "{group}\Voice Changer"; Filename: "{app}\VoiceChanger.exe"
Name: "{autodesktop}\Voice Changer"; Filename: "{app}\VoiceChanger.exe"

[Run]
Filename: "powershell.exe"; Parameters: "-NoProfile -ExecutionPolicy Bypass -File ""{tmp}\install_vbcable.ps1"""; StatusMsg: "Installing VB-CABLE..."; Flags: runhidden waituntilterminated
Filename: "{app}\VoiceChanger.exe"; Description: "Launch Voice Changer"; Flags: postinstall nowait skipifsilent
