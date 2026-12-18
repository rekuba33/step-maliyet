; RS MAP (RS Maliyet Analiz Programı) kurulum sihirbazı (Inno Setup 6)
; Derleme: ISCC /DAppVersion=0.5.0 packaging\installer.iss  (PyInstaller çıktısı dist\RS-MAP hazır olmalı)

#ifndef AppVersion
  #define AppVersion "0.0.0"
#endif
#define AppName "RS MAP"
#define AppFull "RS Maliyet Analiz Programı"
#define AppExe "RS-MAP.exe"

[Setup]
AppId={{7C4B2E1A-5D3F-4A8B-9E21-6F0D3C8A1B52}
AppName={#AppName}
AppVersion={#AppVersion}
AppVerName={#AppName} {#AppVersion}
AppPublisher=RS
DefaultDirName={autopf}\RS MAP
DefaultGroupName=RS MAP
DisableProgramGroupPage=yes
OutputDir=..\dist
OutputBaseFilename=RS-MAP-Kurulum-{#AppVersion}
SetupIconFile=..\stepmaliyet\data\icons\app.ico
UninstallDisplayIcon={app}\{#AppExe}
UninstallDisplayName={#AppName} – {#AppFull}
Compression=lzma2/max
SolidCompression=yes
WizardStyle=modern
ArchitecturesAllowed=x64compatible
ArchitecturesInstallIn64BitMode=x64compatible
PrivilegesRequiredOverridesAllowed=dialog
ChangesAssociations=yes
CloseApplications=yes
; eski adı "RS KMM" olan kurulumun klasörü yerine yeni "RS MAP" klasörü kullanılsın
UsePreviousAppDir=no
UsePreviousGroup=no

[Languages]
Name: "turkish"; MessagesFile: "compiler:Languages\Turkish.isl"

[CustomMessages]
turkish.StartMenuTask=Başlat menüsüne ekle
turkish.AssocTask=.smaliyet maliyet analizi dosyalarını RS MAP ile aç
turkish.OtherTasks=Diğer seçenekler:

[Tasks]
Name: "desktopicon"; Description: "{cm:CreateDesktopIcon}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "startmenu"; Description: "{cm:StartMenuTask}"; GroupDescription: "{cm:AdditionalIcons}"
Name: "assoc"; Description: "{cm:AssocTask}"; GroupDescription: "{cm:OtherTasks}"

[Files]
Source: "..\dist\RS-MAP\*"; DestDir: "{app}"; Flags: ignoreversion recursesubdirs createallsubdirs
Source: "..\stepmaliyet\data\fiyatlar_ornek.txt"; DestDir: "{app}"; Flags: ignoreversion
Source: "..\KULLANIM.md"; DestDir: "{app}"; Flags: ignoreversion

[Icons]
Name: "{group}\{#AppName} – {#AppFull}"; Filename: "{app}\{#AppExe}"; Tasks: startmenu
Name: "{group}\Kullanım Kılavuzu"; Filename: "{app}\KULLANIM.md"; Tasks: startmenu
Name: "{group}\{#AppName} Kaldır"; Filename: "{uninstallexe}"; Tasks: startmenu
Name: "{autodesktop}\{#AppName}"; Filename: "{app}\{#AppExe}"; Tasks: desktopicon

[Registry]
Root: HKA; Subkey: "Software\Classes\RSKMM.Analiz"; ValueType: none; Flags: deletekey
Root: HKA; Subkey: "Software\Classes\.smaliyet"; ValueType: string; ValueName: ""; ValueData: "RSMAP.Analiz"; Flags: uninsdeletevalue; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\RSMAP.Analiz"; ValueType: string; ValueName: ""; ValueData: "RS MAP Maliyet Analizi"; Flags: uninsdeletekey; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\RSMAP.Analiz\DefaultIcon"; ValueType: string; ValueName: ""; ValueData: "{app}\{#AppExe},0"; Tasks: assoc
Root: HKA; Subkey: "Software\Classes\RSMAP.Analiz\shell\open\command"; ValueType: string; ValueName: ""; ValueData: """{app}\{#AppExe}"" ""%1"""; Tasks: assoc

[InstallDelete]
; eski ad (RS KMM, 0.6.0 ve öncesi) kalıntıları
Type: filesandordirs; Name: "{autopf}\RS KMM"
Type: filesandordirs; Name: "{autoprograms}\RS KMM"
Type: files; Name: "{autodesktop}\RS KMM.lnk"

[UninstallDelete]
; kaldırınca program klasöründe kalan her şey (önbellek, geçici dosya) silinsin; ayarlar kullanıcı klasöründe kalır
Type: filesandordirs; Name: "{app}"

[Run]
Filename: "{app}\{#AppExe}"; Description: "{cm:LaunchProgram,{#AppName}}"; Flags: nowait postinstall skipifsilent
