; Instalador completo para Windows: leva o Python e tudo o que o programa precisa lá dentro.
; Construído automaticamente pelo GitHub (.github/workflows/windows.yml). Não precisa de administrador.
#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#ifndef Stage
  #define Stage "..\stage"
#endif

[Setup]
AppId={{6F1D2C3B-8A47-4E59-B0C1-3D5E7A9F2B14}
AppName=Elementais Fortnite
AppVersion={#AppVersion}
AppPublisher=King Drakone
DefaultDirName={localappdata}\Programs\Elementais Fortnite
DefaultGroupName=Elementais Fortnite
DisableProgramGroupPage=yes
PrivilegesRequired=lowest
OutputDir=..\dist
OutputBaseFilename=Elementais-Setup
SetupIconFile={#Stage}\icone.ico
UninstallDisplayIcon={app}\icone.ico
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesInstallIn64BitMode=x64compatible
CloseApplications=yes
RestartApplications=no

[Languages]
#if FileExists(CompilerPath + "Languages\Portuguese.isl")
Name: "pt"; MessagesFile: "compiler:Languages\Portuguese.isl"
#endif
Name: "en"; MessagesFile: "compiler:Default.isl"

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"

[Files]
Source: "{#Stage}\*"; DestDir: "{app}"; Flags: recursesubdirs createallsubdirs ignoreversion

[Icons]
Name: "{autoprograms}\Elementais Fortnite"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\iniciar.py"" --sem-consola"; WorkingDir: "{app}"; IconFilename: "{app}\icone.ico"
Name: "{autodesktop}\Elementais Fortnite"; Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\iniciar.py"" --sem-consola"; WorkingDir: "{app}"; IconFilename: "{app}\icone.ico"; Tasks: desktopicon

[Run]
Filename: "{app}\runtime\pythonw.exe"; Parameters: """{app}\iniciar.py"" --sem-consola"; WorkingDir: "{app}"; Description: "Elementais Fortnite"; Flags: nowait postinstall skipifsilent

[UninstallRun]
Filename: "{app}\runtime\python.exe"; Parameters: "-c ""import arranque; arranque.desativar()"""; WorkingDir: "{app}"; Flags: runhidden skipifdoesntexist; RunOnceId: "ArranqueOff"

[UninstallDelete]
Type: filesandordirs; Name: "{app}"
