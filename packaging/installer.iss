; RS KMM kurulum sihirbazı (Inno Setup 6)
; Derleme: ISCC /DAppVersion=0.5.0 packaging\installer.iss  (PyInstaller çıktısı dist\RS-KMM hazır olmalı)

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "RS KMM"
#define AppExe "RS-KMM.exe"

[Setup]
AppId={{7C4B2E1A-5D3F-4A8B-9E21-6F0D3C8A1B52}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=RS
DefaultDirName={autopf}\RS KMM
DefaultGroupName=RS KMM
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=RS-KMM-Kurulum-{#AppVersion}
SetupIconFile=..\stepmaliyet\data\icons\app.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog
ChangesAssociations=yes
CloseApplications=yes

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[CustomMessages]
turkish.StartMenuTask=Başlat menüsüne ekle
turkish.AssocTask=.smaliyet maliyet analizi dosyalarını RS KMM ile aç
turkish.OtherTasks=Diğer seçenekler:

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "startmenu"; Description: "{cm:StartMenuTask}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "assoc"; Description: "{cm:AssocTask}"; GroupDescription: "{cm:OtherTasks}"

[Files]
Source: "..\dist\RS-KMM\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\stepmaliyet\data\fiyatlar_ornek.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\KULLANIM.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\RS KMM"; Filename: "{app}\{#AppExe}"; Tasks: startmenu
Name: "{group}\Kullanım Kılavuzu"; Filename: "{app}\KULLANIM.md"; Tasks: startmenu
Name: "{group}\RS KMM Kaldır"; Filename: "{uninstallexe}"; Tasks: startmenu
Name: "{autodesktop}\RS KMM"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\.smaliyet"; ValueType: string; ValueName: ""; ValueData: "RSKMM.Analiz"; Flags: uninsdeletevalue; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\RSKMM.Analiz"; ValueType: string; ValueName: ""; ValueData: "RS KMM Maliyet Analizi"; Flags: uninsdeletekey; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\RSKMM.Analiz\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#AppExe},0"; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\RSKMM.Analiz\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""; Tasks: assoc

[UninstallDelete]
; kaldırınca program klasöründe kalan her şey (önbellek, geçici dosya) silinsin; ayarlar kullanıcı klasöründe kalır
Type: filesandordirs; Name: "{app}"

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,RS KMM}"; Flags: nowait postinstall skipifsilent
