; NSIS script NSIS-2
; Install

SetCompressor /SOLID lzma
SetCompressorDictSize 8

; --------------------
; HEADER SIZE: 393595
; START HEADER SIZE: 300
; MAX STRING LENGTH: 1024
; STRING CHARS: 365893

OutFile [NSIS].exe
!include WinMessages.nsh

SilentInstall silent
AutoCloseWindow true
InstallDirRegKey HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Handset WinDriver" UninstallString
LicenseBkColor /windows


; --------------------
; LANG TABLES: 1
; LANG STRINGS: 63

Name "Handset WinDriver 2.01.00.00"
BrandingText " "

; LANG: 1033
LangString LSTR_0 1033 " "
LangString LSTR_1 1033 "$(LSTR_2) Setup"
LangString LSTR_2 1033 "Handset WinDriver 2.01.00.00"
LangString LSTR_5 1033 "Can't write: "
LangString LSTR_8 1033 "Could not find symbol: "
LangString LSTR_9 1033 "Could not load: "
LangString LSTR_12 1033 "Created uninstaller: "
LangString LSTR_13 1033 "Delete file: "
LangString LSTR_14 1033 "Delete on reboot: "
LangString LSTR_16 1033 "Error creating: "
LangString LSTR_17 1033 "Error decompressing data! Corrupted installer?"
LangString LSTR_20 1033 "Execute: "
LangString LSTR_21 1033 "Extract: "
LangString LSTR_22 1033 "Extract: error writing to file "
LangString LSTR_23 1033 "Installer corrupted: invalid opcode"
LangString LSTR_24 1033 "No OLE for: "
LangString LSTR_25 1033 "Output folder: "
LangString LSTR_26 1033 "Remove folder: "
LangString LSTR_29 1033 "Skipped: "
LangString LSTR_30 1033 "Copy Details To Clipboard"
LangString LSTR_36 1033 "Welcome to the $(LSTR_62) Setup Wizard"
LangString LSTR_37 1033 "This wizard will guide you through the installation of $(LSTR_62).$\r$\n$\r$\nIt is recommended that you close all other applications before starting Setup. This will make it possible to update relevant system files without having to reboot your computer.$\r$\n$\r$\n$_CLICK"
LangString LSTR_38 1033 "Error opening file for writing: $\r$\n$\r$\n$0$\r$\n$\r$\nClick Abort to stop the installation,$\r$\nRetry to try again, or$\r$\nIgnore to skip this file."
LangString LSTR_39 1033 "MS Shell Dlg"
LangString LSTR_40 1033 "If you accept the terms of the agreement, click I Agree to continue. You must accept the agreement to install $(LSTR_62)."
LangString LSTR_41 1033 "License Agreement"
LangString LSTR_42 1033 "Please review the license terms before installing $(LSTR_62)."
LangString LSTR_43 1033 "Press Page Down to see the rest of the agreement."
LangString LSTR_44 1033 "Choose Install Location"
LangString LSTR_45 1033 "Choose the folder in which to install $(LSTR_62)."
LangString LSTR_46 1033 Installing
LangString LSTR_47 1033 "Please wait while $(LSTR_62) is being installed."
LangString LSTR_48 1033 "Installation Complete"
LangString LSTR_49 1033 "Setup was completed successfully."
LangString LSTR_50 1033 "Installation Aborted"
LangString LSTR_51 1033 "Setup was not completed successfully."
LangString LSTR_52 1033 &Finish
LangString LSTR_53 1033 "Completing the $(LSTR_62) Setup Wizard"
LangString LSTR_54 1033 "Your computer must be restarted in order to complete the installation of $(LSTR_62). Do you want to reboot now?"
LangString LSTR_55 1033 "Reboot now"
LangString LSTR_56 1033 "I want to manually reboot later"
LangString LSTR_57 1033 "$(LSTR_62) has been installed on your computer.$\r$\n$\r$\nClick Finish to close this wizard."
LangString LSTR_58 1033 0
LangString LSTR_59 1033 8
LangString LSTR_60 1033 "Are you sure you want to quit $(LSTR_2) Setup?"
LangString LSTR_61 1033 Custom
LangString LSTR_62 1033 "Handset WinDriver 2.01.00.00"


; --------------------
; VARIABLES: 8

Var _0_
Var _1_
Var _2_
Var _3_
Var _4_
Var _5_
Var _6_
Var _7_


InstType $(LSTR_61)    ;  Custom
InstallDir "$PROGRAMFILES\Handset WinDriver"
; install_directory_auto_append = "Handset WinDriver"
; wininit = $WINDIR\wininit.ini


; --------------------
; PAGES: 6

; Page 0
PageEx custom
  PageCallbacks func_0 func_67
PageExEnd

; Page 1
PageEx license
  PageCallbacks func_68 func_73 func_77
  Caption " "
  LicenseText $(LSTR_40)    ;  "If you accept the terms of the agreement, click I Agree to continue. You must accept the agreement to install $(LSTR_62)." "Handset WinDriver 2.01.00.00"
  LicenseData [LICENSE].rtf
PageExEnd

; Page 2
PageEx directory
  PageCallbacks func_78 func_83 func_84
  Caption " "
PageExEnd

; Page 3
PageEx instfiles
  PageCallbacks func_85 func_90 func_91
  Caption " "
PageExEnd

/*
; Page 4
Page COMPLETED
*/

; Page 5
PageEx custom
  PageCallbacks func_104 func_206
  Caption " "
PageExEnd


; --------------------
; SECTIONS: 2
; COMMANDS: 879

Function func_0    ; Page 0, Pre
  WriteINIStr $PLUGINSDIR\ioSpecial.ini Settings NumFields 3
  WriteINIStr $PLUGINSDIR\ioSpecial.ini Settings NextButtonText ""
  WriteINIStr $PLUGINSDIR\ioSpecial.ini Settings CancelEnabled ""
  Push $(LSTR_36)    ;  "Welcome to the $(LSTR_62) Setup Wizard" "Handset WinDriver 2.01.00.00"
  Call func_238
  Pop $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 2" Text $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 2" Bottom 38
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 3" Top 45
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 3" Bottom 185
  Push $(LSTR_37)    ;  "This wizard will guide you through the installation of $(LSTR_62).$\r$\n$\r$\nIt is recommended that you close all other applications before starting Setup. This will make it possible to update relevant system files without having to reboot your computer.$\r$\n$\r$\n$_CLICK" "Handset WinDriver 2.01.00.00"
  Call func_238
  Pop $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 3" Text $_5_
  LockWindow on
  GetDlgItem $_5_ $HWNDPARENT 1028
  ShowWindow $_5_ ${SW_HIDE}
  GetDlgItem $_5_ $HWNDPARENT 1256
  ShowWindow $_5_ ${SW_HIDE}
  GetDlgItem $_5_ $HWNDPARENT 1035
  ShowWindow $_5_ ${SW_HIDE}
  GetDlgItem $_5_ $HWNDPARENT 1037
  ShowWindow $_5_ ${SW_HIDE}
  GetDlgItem $_5_ $HWNDPARENT 1038
  ShowWindow $_5_ ${SW_HIDE}
  GetDlgItem $_5_ $HWNDPARENT 1039
  ShowWindow $_5_ ${SW_HIDE}
  GetDlgItem $_5_ $HWNDPARENT 1045
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  LockWindow off
  InstallOptions::initDialog $PLUGINSDIR\ioSpecial.ini
    ; Call Initialize_____Plugins
    ; SetOverwrite off
    ; File $PLUGINSDIR\InstallOptions.dll
    ; SetDetailsPrint lastused
    ; Push $PLUGINSDIR\ioSpecial.ini
    ; CallInstDLL $PLUGINSDIR\InstallOptions.dll initDialog
  Pop $_7_
  SetCtlColors $_7_ "" 0xFFFFFF
  GetDlgItem $_5_ $_7_ 1201
  SetCtlColors $_5_ "" 0xFFFFFF
  CreateFont $_6_ $(LSTR_39) 12 700    ;  "MS Shell Dlg"
  SendMessage $_5_ ${WM_SETFONT} $_6_ 0
  GetDlgItem $_5_ $_7_ 1202
  SetCtlColors $_5_ "" 0xFFFFFF
  Push $0
  InstallOptions::show
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\InstallOptions.dll
    ; SetDetailsPrint lastused
    ; CallInstDLL $PLUGINSDIR\InstallOptions.dll show
  Pop $0
  Pop $0
  LockWindow on
  GetDlgItem $_5_ $HWNDPARENT 1028
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  GetDlgItem $_5_ $HWNDPARENT 1256
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  GetDlgItem $_5_ $HWNDPARENT 1035
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  GetDlgItem $_5_ $HWNDPARENT 1037
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  GetDlgItem $_5_ $HWNDPARENT 1038
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  GetDlgItem $_5_ $HWNDPARENT 1039
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  GetDlgItem $_5_ $HWNDPARENT 1045
  ShowWindow $_5_ ${SW_HIDE}
  LockWindow off
FunctionEnd


Function func_67    ; Page 0, Leave
FunctionEnd


Function func_68    ; Page 1, Pre
  GetDlgItem $_5_ $HWNDPARENT 1037
  SendMessage $_5_ ${WM_SETTEXT} 0 STR:$(LSTR_41)    ;  "License Agreement"
  GetDlgItem $_5_ $HWNDPARENT 1038
  SendMessage $_5_ ${WM_SETTEXT} 0 STR:$(LSTR_42)    ;  "Please review the license terms before installing $(LSTR_62)." "Handset WinDriver 2.01.00.00"
FunctionEnd


Function func_73    ; Page 1, Show
  FindWindow $_5_ "#32770" "" $HWNDPARENT
  GetDlgItem $_5_ $_5_ 1040
  SendMessage $_5_ ${WM_SETTEXT} 0 STR:$(LSTR_43)    ;  "Press Page Down to see the rest of the agreement."
FunctionEnd


Function func_77    ; Page 1, Leave
FunctionEnd


Function func_78    ; Page 2, Pre
  GetDlgItem $_5_ $HWNDPARENT 1037
  SendMessage $_5_ ${WM_SETTEXT} 0 STR:$(LSTR_44)    ;  "Choose Install Location"
  GetDlgItem $_5_ $HWNDPARENT 1038
  SendMessage $_5_ ${WM_SETTEXT} 0 STR:$(LSTR_45)    ;  "Choose the folder in which to install $(LSTR_62)." "Handset WinDriver 2.01.00.00"
FunctionEnd


Function func_83    ; Page 2, Show
FunctionEnd


Function func_84    ; Page 2, Leave
FunctionEnd


Function func_85    ; Page 3, Pre
  GetDlgItem $_5_ $HWNDPARENT 1037
  SendMessage $_5_ ${WM_SETTEXT} 0 STR:$(LSTR_46)    ;  Installing
  GetDlgItem $_5_ $HWNDPARENT 1038
  SendMessage $_5_ ${WM_SETTEXT} 0 STR:$(LSTR_47)    ;  "Please wait while $(LSTR_62) is being installed." "Handset WinDriver 2.01.00.00"
FunctionEnd


Function func_90    ; Page 3, Show
FunctionEnd


Function func_91    ; Page 3, Leave
  IfAbort label_97
  GetDlgItem $_5_ $HWNDPARENT 1037
  SendMessage $_5_ ${WM_SETTEXT} 0 STR:$(LSTR_48)    ;  "Installation Complete"
  GetDlgItem $_5_ $HWNDPARENT 1038
  SendMessage $_5_ ${WM_SETTEXT} 0 STR:$(LSTR_49)    ;  "Setup was completed successfully."
  Goto label_101
label_97:
  GetDlgItem $_5_ $HWNDPARENT 1037
  SendMessage $_5_ ${WM_SETTEXT} 0 STR:$(LSTR_50)    ;  "Installation Aborted"
  GetDlgItem $_5_ $HWNDPARENT 1038
  SendMessage $_5_ ${WM_SETTEXT} 0 STR:$(LSTR_51)    ;  "Setup was not completed successfully."
label_101:
  IfAbort label_103
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Handset WinDriver" NSIS:Language $LANGUAGE
label_103:
FunctionEnd


Function func_104    ; Page 5, Pre
  Push $(LSTR_52)    ;  &Finish
  Call func_238
  Pop $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini Settings NextButtonText $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 2" Bottom 38
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 3" Top 45
  Push $(LSTR_53)    ;  "Completing the $(LSTR_62) Setup Wizard" "Handset WinDriver 2.01.00.00"
  Call func_238
  Pop $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 2" Text $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 3" Bottom 185
  IfRebootFlag 0 label_143
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 3" Bottom 85
  Push $(LSTR_54)    ;  "Your computer must be restarted in order to complete the installation of $(LSTR_62). Do you want to reboot now?" "Handset WinDriver 2.01.00.00"
  Call func_238
  Pop $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 3" Text $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini Settings Numfields 5
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 4" Type RadioButton
  Push $(LSTR_55)    ;  "Reboot now"
  Call func_238
  Pop $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 4" Text $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 4" Left 120
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 4" Right 321
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 4" Top 90
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 4" Bottom 100
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 5" Type RadioButton
  Push $(LSTR_56)    ;  "I want to manually reboot later"
  Call func_238
  Pop $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 5" Text $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 5" Left 120
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 5" Right 321
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 5" Top 110
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 5" Bottom 120
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 4" State 1
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 5" State 0
  Goto label_147
label_143:
  Push $(LSTR_57)    ;  "$(LSTR_62) has been installed on your computer.$\r$\n$\r$\nClick Finish to close this wizard." "Handset WinDriver 2.01.00.00"
  Call func_238
  Pop $_5_
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 3" Text $_5_
label_147:
  LockWindow on
  GetDlgItem $_5_ $HWNDPARENT 1028
  ShowWindow $_5_ ${SW_HIDE}
  GetDlgItem $_5_ $HWNDPARENT 1256
  ShowWindow $_5_ ${SW_HIDE}
  GetDlgItem $_5_ $HWNDPARENT 1035
  ShowWindow $_5_ ${SW_HIDE}
  GetDlgItem $_5_ $HWNDPARENT 1037
  ShowWindow $_5_ ${SW_HIDE}
  GetDlgItem $_5_ $HWNDPARENT 1038
  ShowWindow $_5_ ${SW_HIDE}
  GetDlgItem $_5_ $HWNDPARENT 1039
  ShowWindow $_5_ ${SW_HIDE}
  GetDlgItem $_5_ $HWNDPARENT 1045
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  LockWindow off
  InstallOptions::initDialog $PLUGINSDIR\ioSpecial.ini
    ; Call Initialize_____Plugins
    ; AllowSkipFiles off
    ; File $PLUGINSDIR\InstallOptions.dll
    ; SetDetailsPrint lastused
    ; Push $PLUGINSDIR\ioSpecial.ini
    ; CallInstDLL $PLUGINSDIR\InstallOptions.dll initDialog
  Pop $_7_
  SetCtlColors $_7_ "" 0xFFFFFF
  GetDlgItem $_5_ $_7_ 1201
  SetCtlColors $_5_ "" 0xFFFFFF
  CreateFont $_6_ $(LSTR_39) 12 700    ;  "MS Shell Dlg"
  SendMessage $_5_ ${WM_SETFONT} $_6_ 0
  GetDlgItem $_5_ $_7_ 1202
  SetCtlColors $_5_ "" 0xFFFFFF
  IfRebootFlag 0 label_182
  GetDlgItem $_5_ $_7_ 1203
  SetCtlColors $_5_ "" 0xFFFFFF
  GetDlgItem $_5_ $_7_ 1204
  SetCtlColors $_5_ "" 0xFFFFFF
  Goto label_182
label_182:
  Push $0
  InstallOptions::show
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\InstallOptions.dll
    ; SetDetailsPrint lastused
    ; CallInstDLL $PLUGINSDIR\InstallOptions.dll show
  Pop $0
  Pop $0
  LockWindow on
  GetDlgItem $_5_ $HWNDPARENT 1028
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  GetDlgItem $_5_ $HWNDPARENT 1256
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  GetDlgItem $_5_ $HWNDPARENT 1035
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  GetDlgItem $_5_ $HWNDPARENT 1037
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  GetDlgItem $_5_ $HWNDPARENT 1038
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  GetDlgItem $_5_ $HWNDPARENT 1039
  ShowWindow $_5_ ${SW_SHOWNORMAL}
  GetDlgItem $_5_ $HWNDPARENT 1045
  ShowWindow $_5_ ${SW_HIDE}
  LockWindow off
FunctionEnd


Function func_206    ; Page 5, Leave
  IfRebootFlag 0 label_212
  ReadINIStr $_5_ $PLUGINSDIR\ioSpecial.ini "Field 4" State
  StrCmp $_5_ 1 0 label_211
  Reboot
    ; Quit
label_211:
  Return

label_212:
FunctionEnd


Function .onGUIInit
  InitPluginsDir
    ; Call Initialize_____Plugins
    ; SetDetailsPrint lastused
  SetOverwrite on
  AllowSkipFiles on
  File $PLUGINSDIR\ioSpecial.ini
  WriteINIStr $PLUGINSDIR\ioSpecial.ini Settings RTL $(LSTR_58)    ;  0
  File $PLUGINSDIR\modern-wizard.bmp
  WriteINIStr $PLUGINSDIR\ioSpecial.ini "Field 1" Text $PLUGINSDIR\modern-wizard.bmp
  GetDlgItem $_5_ $HWNDPARENT 1037
  CreateFont $_6_ $(LSTR_39) $(LSTR_59) 700    ;  "MS Shell Dlg" 8
  SendMessage $_5_ ${WM_SETFONT} $_6_ 0
  SetCtlColors $_5_ "" 0xFFFFFF
  GetDlgItem $_5_ $HWNDPARENT 1038
  SetCtlColors $_5_ "" 0xFFFFFF
  GetDlgItem $_5_ $HWNDPARENT 1034
  SetCtlColors $_5_ "" 0xFFFFFF
  GetDlgItem $_5_ $HWNDPARENT 1039
  SetCtlColors $_5_ "" 0xFFFFFF
  GetDlgItem $_5_ $HWNDPARENT 1028
  SetCtlColors $_5_ /BRANDING ""
  GetDlgItem $_5_ $HWNDPARENT 1256
  SetCtlColors $_5_ /BRANDING ""
  SendMessage $_5_ ${WM_SETTEXT} 0 "STR:$(LSTR_0) "    ;  " "
FunctionEnd


Function .onUserAbort
  MessageBox MB_YESNO|MB_ICONEXCLAMATION $(LSTR_60) IDYES label_237    ;  "Are you sure you want to quit $(LSTR_2) Setup?" "Handset WinDriver 2.01.00.00"
  Abort
label_237:
FunctionEnd


Function func_238
  Exch $0
    ; Push $0
    ; Exch
    ; Pop $0
  Push $1
  Push $2
  Push $3
  Push $4
  StrCpy $1 ""
  StrLen $3 $0
  IntOp $3 $3 - 1
  StrCpy $4 0
  Goto label_251
label_250:
  IntOp $4 $4 + 1
label_251:
  IntCmp $4 $3 0 0 label_268
  StrCpy $2 $0 1 $4
  StrCmp $2 \ 0 label_256
  StrCpy $2 \\
  Goto label_264
label_256:
  StrCmp $2 $\r 0 label_259
  StrCpy $2 \r
  Goto label_264
label_259:
  StrCmp $2 $\n 0 label_262
  StrCpy $2 \n
  Goto label_264
label_262:
  StrCmp $2 $\t 0 label_264
  StrCpy $2 \t
label_264:
  StrCpy $1 $1$2
  Goto label_250
  Goto label_250
  Goto label_268
label_268:
  StrCpy $0 $1
  Pop $4
  Pop $3
  Pop $2
  Pop $1
  Exch $0
    ; Push $0
    ; Exch
    ; Pop $0
FunctionEnd


Section MainSection ; Section_0
  ; AddSize 13401
  Push ""
  Push L
  Call :label_281
  Goto label_450
label_281:
  Exch $1
    ; Push $1
    ; Exch
    ; Pop $1
  Exch
  Exch $0
    ; Push $0
    ; Exch
    ; Pop $0
  Exch
  Push $2
  Push $3
  Push $4
  Push $5
  Push $6
  Push $7
  ClearErrors
  StrCmp $1 L label_321
  StrCmp $1 A label_305
  StrCmp $1 C label_305
  StrCmp $1 M label_305
  StrCmp $1 LS label_321
  StrCmp $1 AS label_305
  StrCmp $1 CS label_305
  StrCmp $1 MS label_305
  Goto label_413
label_305:
  IfFileExists $0 0 label_413
  System::Call "*(i,l,l,l,i,i,i,i,&t260,&t14) i .r6"
    ; Call Initialize_____Plugins
    ; SetOverwrite off
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push "*(i,l,l,l,i,i,i,i,&t260,&t14) i .r6"
    ; CallInstDLL $PLUGINSDIR\System.dll Call
  System::Call "kernel32::FindFirstFileA(t,i)i(r0,r6) .r2"
    ; Call Initialize_____Plugins
    ; AllowSkipFiles off
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push "kernel32::FindFirstFileA(t,i)i(r0,r6) .r2"
    ; CallInstDLL $PLUGINSDIR\System.dll Call
  System::Call kernel32::FindClose(i)i(r2)
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push kernel32::FindClose(i)i(r2)
    ; CallInstDLL $PLUGINSDIR\System.dll Call
label_321:
  System::Call "*(&i2,&i2,&i2,&i2,&i2,&i2,&i2,&i2) i .r7"
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push "*(&i2,&i2,&i2,&i2,&i2,&i2,&i2,&i2) i .r7"
    ; CallInstDLL $PLUGINSDIR\System.dll Call
  StrCmp $1 L 0 label_333
  System::Call kernel32::GetLocalTime(i)i(r7)
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push kernel32::GetLocalTime(i)i(r7)
    ; CallInstDLL $PLUGINSDIR\System.dll Call
  Goto label_374
label_333:
  StrCmp $1 LS 0 label_340
  System::Call kernel32::GetSystemTime(i)i(r7)
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push kernel32::GetSystemTime(i)i(r7)
    ; CallInstDLL $PLUGINSDIR\System.dll Call
  Goto label_374
label_340:
  System::Call *$6(i,l,l,l,i,i,i,i,&t260,&t14)i(,.r4,.r3,.r2)
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push *$6(i,l,l,l,i,i,i,i,&t260,&t14)i(,.r4,.r3,.r2)
    ; CallInstDLL $PLUGINSDIR\System.dll Call
  System::Free $6
    ; Call Initialize_____Plugins
    ; AllowSkipFiles on
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push $6
    ; CallInstDLL $PLUGINSDIR\System.dll Free
  StrCmp $1 A 0 label_353
  StrCpy $2 $3
  Goto label_364
label_353:
  StrCmp $1 C 0 label_356
  StrCpy $2 $4
  Goto label_364
label_356:
  StrCmp $1 M label_364
  StrCmp $1 AS label_369
  StrCmp $1 CS 0 label_361
  StrCpy $3 $4
  Goto label_369
label_361:
  StrCmp $1 MS 0 label_364
  StrCpy $3 $2
  Goto label_369
label_364:
  System::Call kernel32::FileTimeToLocalFileTime(*l,*l)i(r2,.r3)
    ; Call Initialize_____Plugins
    ; AllowSkipFiles off
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push kernel32::FileTimeToLocalFileTime(*l,*l)i(r2,.r3)
    ; CallInstDLL $PLUGINSDIR\System.dll Call
label_369:
  System::Call kernel32::FileTimeToSystemTime(*l,i)i(r3,r7)
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push kernel32::FileTimeToSystemTime(*l,i)i(r3,r7)
    ; CallInstDLL $PLUGINSDIR\System.dll Call
label_374:
  System::Call *$7(&i2,&i2,&i2,&i2,&i2,&i2,&i2,&i2)i(.r5,.r6,.r4,.r0,.r3,.r2,.r1,)
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push *$7(&i2,&i2,&i2,&i2,&i2,&i2,&i2,&i2)i(.r5,.r6,.r4,.r0,.r3,.r2,.r1,)
    ; CallInstDLL $PLUGINSDIR\System.dll Call
  System::Free $7
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push $7
    ; CallInstDLL $PLUGINSDIR\System.dll Free
  IntCmp $0 9 0 0 label_386
  StrCpy $0 0$0
label_386:
  IntCmp $1 9 0 0 label_388
  StrCpy $1 0$1
label_388:
  IntCmp $2 9 0 0 label_390
  StrCpy $2 0$2
label_390:
  IntCmp $6 9 0 0 label_392
  StrCpy $6 0$6
label_392:
  StrCmp $4 0 0 label_395
  StrCpy $4 Sunday
  Goto label_421
label_395:
  StrCmp $4 1 0 label_398
  StrCpy $4 Monday
  Goto label_421
label_398:
  StrCmp $4 2 0 label_401
  StrCpy $4 Tuesday
  Goto label_421
label_401:
  StrCmp $4 3 0 label_404
  StrCpy $4 Wednesday
  Goto label_421
label_404:
  StrCmp $4 4 0 label_407
  StrCpy $4 Thursday
  Goto label_421
label_407:
  StrCmp $4 5 0 label_410
  StrCpy $4 Friday
  Goto label_421
label_410:
  StrCmp $4 6 0 label_413
  StrCpy $4 Saturday
  Goto label_421
label_413:
  SetErrors
  StrCpy $0 ""
  StrCpy $1 ""
  StrCpy $2 ""
  StrCpy $3 ""
  StrCpy $4 ""
  StrCpy $5 ""
  StrCpy $6 ""
label_421:
  Pop $7
  Exch $6
    ; Push $6
    ; Exch
    ; Pop $6
  Exch
  Exch $5
    ; Push $5
    ; Exch
    ; Pop $5
  Exch 2
  Exch $4
    ; Push $4
    ; Exch
    ; Pop $4
  Exch 3
  Exch $3
    ; Push $3
    ; Exch
    ; Pop $3
  Exch 4
  Exch $2
    ; Push $2
    ; Exch
    ; Pop $2
  Exch 5
  Exch $1
    ; Push $1
    ; Exch
    ; Pop $1
  Exch 6
  Exch $0
    ; Push $0
    ; Exch
    ; Pop $0
  Return

label_450:
  Pop $0
  Pop $1
  Pop $2
  Pop $3
  Pop $4
  Pop $5
  Pop $6
  nsislog::Log C:\NSI_DriverInstall.log "$0/$1/$2 $4:$5:$6 PRODUCT_NAME:Handset WinDriver-PRODUCT_VERSION:2.01.00.00 <MainSection-1>"
    ; Call Initialize_____Plugins
    ; AllowSkipFiles on
    ; File $PLUGINSDIR\nsislog.dll
    ; SetDetailsPrint lastused
    ; Push "$0/$1/$2 $4:$5:$6 PRODUCT_NAME:Handset WinDriver-PRODUCT_VERSION:2.01.00.00 <MainSection-1>"
    ; Push C:\NSI_DriverInstall.log
    ; CallInstDLL $PLUGINSDIR\nsislog.dll Log
  Call func_856
  SetOutPath $INSTDIR
  StrCpy $_OUTDIR $OUTDIR
  SetOverwrite ifnewer
  File DriverSetup.exe
  File DriverUninstall.exe
  File LocateDevice.dll
  File devsetup32.exe
  File devsetup64.exe
  File "release notes.txt"
  SetOutPath $_OUTDIR\Driver
  File install.xml
  SetOutPath $_OUTDIR\Driver\X64
  File WUDFUpdate_01009.dll
  File WdfCoInstaller01009.dll
  File androidwinusb.cat
  File cdc-acm.inf
  File diagswitchdrv.inf
  File diagswitchdrv.sys
  File diagswitchdrva64.cat
  File ew_ccgpfilter.cat
  File ew_usbccgpfilter.inf
  File ew_usbccgpfilter.sys
  File hw_ctrlfakedev.inf
  File hw_ctrlfakedev.sys
  File hw_ctrlfakedeva64.cat
  File hw_goadb.inf
  File hw_gohdb.cat
  File hw_gohdb.inf
  File hw_quser.cat
  File hw_quser.inf
  File hw_quusbmdm.sys
  File hw_usbdev.cat
  File hw_usbdev.inf
  File hw_usbdev.sys
  File hw_usbvcom.cat
  File hw_usbvcom.inf
  File hw_usbvcom.sys
  File mtk_cdc_acm.cat
  File qu_usb_serial.cat
  File qu_usb_serial.inf
  File qu_usb_serial.sys
  File usbser.sys
  File winusbcoinstaller2.dll
  SetOutPath $_OUTDIR\Driver\X86
  File WUDFUpdate_01009.dll
  File WceIS.inf
  File WdfCoInstaller01009.dll
  File androidwinusb.cat
  File cdc-acm.inf
  File diagswitchdrv.inf
  File diagswitchdrv.sys
  File diagswitchdrv86.cat
  File ew_ccgpfilter.cat
  File ew_usbccgpfilter.inf
  File ew_usbccgpfilter.sys
  File hw_ctrlfakedev.inf
  File hw_ctrlfakedev.sys
  File hw_ctrlfakedev86.cat
  File hw_goadb.inf
  File hw_gohdb.cat
  File hw_gohdb.inf
  File hw_quser.cat
  File hw_quser.inf
  File hw_quusbmdm.sys
  File hw_usbdev.cat
  File hw_usbdev.inf
  File hw_usbdev.sys
  File hw_usbvcom.cat
  File hw_usbvcom.inf
  File hw_usbvcom.sys
  File mtk_cdc_acm.cat
  File qu_usb_serial.cat
  File qu_usb_serial.inf
  File qu_usb_serial.sys
  File usbser.sys
  File wceis.cat
  File winusbcoinstaller2.dll
  SetOutPath $_OUTDIR
  ExecWait $\"$INSTDIR\DriverSetup.exe$\"
  Delete $INSTDIR\Driver\Driver.7z
SectionEnd


Section ; Section_1
  Push ""
  Push L
  Call :label_281
  Pop $0
  Pop $1
  Pop $2
  Pop $3
  Pop $4
  Pop $5
  Pop $6
  nsislog::Log C:\NSI_DriverInstall.log "$0/$1/$2 $4:$5:$6 WriteUninstaller <$INSTDIR\uninst.exe> begin <Post-1>"
    ; Call Initialize_____Plugins
    ; SetOverwrite off
    ; File $PLUGINSDIR\nsislog.dll
    ; SetDetailsPrint lastused
    ; Push "$0/$1/$2 $4:$5:$6 WriteUninstaller <$INSTDIR\uninst.exe> begin <Post-1>"
    ; Push C:\NSI_DriverInstall.log
    ; CallInstDLL $PLUGINSDIR\nsislog.dll Log
  WriteUninstaller $INSTDIR\uninst.exe ;  $INSTDIR\$INSTDIR\uninst.exe
  Push ""
  Push L
  Call :label_281
  Pop $0
  Pop $1
  Pop $2
  Pop $3
  Pop $4
  Pop $5
  Pop $6
  nsislog::Log C:\NSI_DriverInstall.log "$0/$1/$2 $4:$5:$6 WriteUninstaller <$INSTDIR\uninst.exe> end <Post-2>"
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\nsislog.dll
    ; SetDetailsPrint lastused
    ; Push "$0/$1/$2 $4:$5:$6 WriteUninstaller <$INSTDIR\uninst.exe> end <Post-2>"
    ; Push C:\NSI_DriverInstall.log
    ; CallInstDLL $PLUGINSDIR\nsislog.dll Log
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\App Paths\devsetup64.exe" "" $INSTDIR\devsetup64.exe
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Handset WinDriver" DisplayName $(LSTR_2)    ;  "Handset WinDriver 2.01.00.00"
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Handset WinDriver" UninstallString $INSTDIR\uninst.exe
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Handset WinDriver" DisplayIcon $INSTDIR\uninst.exe
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Handset WinDriver" DisplayVersion 2.01.00.00
  WriteRegStr HKLM "Software\Microsoft\Windows\CurrentVersion\Uninstall\Handset WinDriver" Publisher "Huawei technologies Co., Ltd."
label_583:
  Push $INSTDIR\uninst.exe
  Call :label_586
  Goto label_608
label_586:
  Exch $0
    ; Push $0
    ; Exch
    ; Pop $0
  Push $1
  Push $2
label_591:
  StrCpy $2 $0 1 -1
  StrCmp $2 \ 0 label_595
  StrCpy $0 $0 -1
  Goto label_591
label_595:
  StrCpy $1 0
label_596:
  IntOp $1 $1 - 1
  StrCpy $2 $0 1 $1
  StrCmp $2 "" label_602
  StrCmp $2 \ 0 label_596
  IntOp $1 $1 + 1
  StrCpy $0 $0 "" $1
label_602:
  Pop $2
  Pop $1
  Exch $0
    ; Push $0
    ; Exch
    ; Pop $0
  Return

label_608:
  Pop $R0
  Push ""
  Push L
  Call :label_281
  Pop $0
  Pop $1
  Pop $2
  Pop $3
  Pop $4
  Pop $5
  Pop $6
  nsislog::Log C:\NSI_DriverInstall.log "$0/$1/$2 $4:$5:$6 $R0 <Post-3(In loop)>"
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\nsislog.dll
    ; SetDetailsPrint lastused
    ; Push "$0/$1/$2 $4:$5:$6 $R0 <Post-3(In loop)>"
    ; Push C:\NSI_DriverInstall.log
    ; CallInstDLL $PLUGINSDIR\nsislog.dll Log
  StrCmp $R0 "" 0 label_645
  WriteUninstaller $INSTDIR\uninst.exe ;  $INSTDIR\$INSTDIR\uninst.exe
  Push ""
  Push L
  Call :label_281
  Pop $0
  Pop $1
  Pop $2
  Pop $3
  Pop $4
  Pop $5
  Pop $6
  nsislog::Log C:\NSI_DriverInstall.log "$0/$1/$2 $4:$5:$6 WriteUninstaller <$INSTDIR\uninst.exe> again <Post-4(In loop)>"
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\nsislog.dll
    ; SetDetailsPrint lastused
    ; Push "$0/$1/$2 $4:$5:$6 WriteUninstaller <$INSTDIR\uninst.exe> again <Post-4(In loop)>"
    ; Push C:\NSI_DriverInstall.log
    ; CallInstDLL $PLUGINSDIR\nsislog.dll Log
  Goto label_583
  Goto label_663
label_645:
  StrCmp $R0 uninst.exe 0 label_663
  Push ""
  Push L
  Call :label_281
  Pop $0
  Pop $1
  Pop $2
  Pop $3
  Pop $4
  Pop $5
  Pop $6
  nsislog::Log C:\NSI_DriverInstall.log "$0/$1/$2 $4:$5:$6 <$INSTDIR\uninst.exe> writeOK <Post-5(In loop)>"
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\nsislog.dll
    ; SetDetailsPrint lastused
    ; Push "$0/$1/$2 $4:$5:$6 <$INSTDIR\uninst.exe> writeOK <Post-5(In loop)>"
    ; Push C:\NSI_DriverInstall.log
    ; CallInstDLL $PLUGINSDIR\nsislog.dll Log
  Goto label_663
label_663:
SectionEnd


Function func_664
  Exch $R1
    ; Push $R1
    ; Exch
    ; Pop $R1
  Exch
  Exch $R2
    ; Push $R2
    ; Exch
    ; Pop $R2
  Push $R3
  Push $R4
  Push $R5
  StrLen $R3 $R1
  StrCpy $R4 0
label_676:
  StrCpy $R5 $R2 $R3 $R4
  StrCmp $R5 $R1 label_681
  StrCmp $R5 "" label_681
  IntOp $R4 $R4 + 1
  Goto label_676
label_681:
  StrCpy $R1 $R2 "" $R4
  Pop $R5
  Pop $R4
  Pop $R3
  Pop $R2
  Exch $R1
    ; Push $R1
    ; Exch
    ; Pop $R1
FunctionEnd


Function func_690
  Push $R0
  Push $R1
  Push $R2
  Push $R3
  StrCpy $R2 1
  StrLen $R3 $CMDLINE
  StrCpy $R0 $CMDLINE $R2
  StrCmp $R0 $\" 0 label_700
  StrCpy $R1 $\"
  Goto label_701
label_700:
  StrCpy $R1 " "
label_701:
  IntOp $R2 $R2 + 1
  StrCpy $R0 $CMDLINE 1 $R2
  StrCmp $R0 $R1 label_706
  StrCmp $R2 $R3 label_706
  Goto label_701
label_706:
  IntOp $R2 $R2 + 1
  StrCpy $R0 $CMDLINE 1 $R2
  StrCmp $R0 " " label_706
  StrCpy $R0 $CMDLINE "" $R2
  Pop $R3
  Pop $R2
  Pop $R1
  Exch $R0
    ; Push $R0
    ; Exch
    ; Pop $R0
FunctionEnd


Function .onInit
  System::Call "kernel32::CreateMutexA(i 0, i 0, t $\"HandsetWinDriver$\") i .r1 ?e"
    ; Call Initialize_____Plugins
    ; AllowSkipFiles off
    ; File $PLUGINSDIR\System.dll
    ; SetDetailsPrint lastused
    ; Push "kernel32::CreateMutexA(i 0, i 0, t $\"HandsetWinDriver$\") i .r1 ?e"
    ; CallInstDLL $PLUGINSDIR\System.dll Call
  Pop $R0
  StrCmp $R0 0 label_726
  Abort
  Call func_690
label_726:
  Pop $2
  Push $2
  Push -s
  Call func_664
  Pop $0
  StrCmp $0 "" label_733 label_732
label_732:
  SetSilent silent
label_733:
  Push $2
  Push -f2
  Call func_664
  Pop $0
  StrCpy $_4_ $0
  StrCpy $_1_ "Software\Microsoft\Windows\CurrentVersion\Uninstall\Handset WinDriver"
  ReadRegStr $_3_ HKLM $_1_ DisplayVersion
  Push ""
  Push L
  Call :label_281
  Pop $0
  Pop $1
  Pop $2
  Pop $3
  Pop $4
  Pop $5
  Pop $6
  nsislog::Log C:\NSI_DriverInstall.log "$0/$1/$2 $4:$5:$6 $_3_ <.onInit-2>"
    ; Call Initialize_____Plugins
    ; AllowSkipFiles on
    ; File $PLUGINSDIR\nsislog.dll
    ; SetDetailsPrint lastused
    ; Push "$0/$1/$2 $4:$5:$6 $_3_ <.onInit-2>"
    ; Push C:\NSI_DriverInstall.log
    ; CallInstDLL $PLUGINSDIR\nsislog.dll Log
  StrCmp $_3_ "" 0 label_759
  Goto label_855
  Goto label_805
label_759:
  StrCmp $_3_ 1.01.00.00 0 label_762
  Goto label_805
  Goto label_805
label_762:
  StrCmp $_3_ 1.01.01.00 0 label_765
  Goto label_805
  Goto label_805
label_765:
  StrCmp $_3_ 1.01.02.00 0 label_768
  Goto label_805
  Goto label_805
label_768:
  StrCmp $_3_ 1.01.03.00 0 label_771
  Goto label_805
  Goto label_805
label_771:
  StrCmp $_3_ 1.02.00.00 0 label_774
  Goto label_805
  Goto label_805
label_774:
  StrCmp $_3_ 1.02.01.00 0 label_777
  Goto label_805
  Goto label_805
label_777:
  StrCmp $_3_ 1.02.02.00 0 label_780
  Goto label_805
  Goto label_805
label_780:
  StrCmp $_3_ 1.02.03.00 0 label_783
  Goto label_805
  Goto label_805
label_783:
  StrCmp $_3_ 1.02.04.00 0 label_786
  Goto label_805
  Goto label_805
label_786:
  StrCmp $_3_ 1.03.00.00 0 label_789
  Goto label_805
  Goto label_805
label_789:
  StrCmp $_3_ 1.03.01.00 0 label_792
  Goto label_805
  Goto label_805
label_792:
  StrCmp $_3_ 1.03.02.00 0 label_795
  Goto label_805
  Goto label_805
label_795:
  StrCmp $_3_ 1.05.00.00 0 label_798
  Goto label_805
  Goto label_805
label_798:
  StrCmp $_3_ 2.00.00.00 0 label_801
  Goto label_805
  Goto label_805
label_801:
  StrCmp $_3_ 2.01.00.00 0 label_804
  Goto label_805
  Goto label_805
label_804:
  Abort
label_805:
  StrCpy $_0_ "Software\Microsoft\Windows\CurrentVersion\Uninstall\Handset WinDriver"
  ReadRegStr $_2_ HKLM $_0_ UninstallString
  Push ""
  Push L
  Call :label_281
  Pop $0
  Pop $1
  Pop $2
  Pop $3
  Pop $4
  Pop $5
  Pop $6
  nsislog::Log C:\NSI_DriverInstall.log "$0/$1/$2 $4:$5:$6 $_2_ <.onInit-4>"
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\nsislog.dll
    ; SetDetailsPrint lastused
    ; Push "$0/$1/$2 $4:$5:$6 $_2_ <.onInit-4>"
    ; Push C:\NSI_DriverInstall.log
    ; CallInstDLL $PLUGINSDIR\nsislog.dll Log
  StrCmp $_2_ "" label_855 label_824
label_824:
  IfSilent label_854 label_825
label_825:
  UserInfo::GetAccountType
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\UserInfo.dll
    ; SetDetailsPrint lastused
    ; CallInstDLL $PLUGINSDIR\UserInfo.dll GetAccountType
  Pop $1
  StrCmp $1 Admin label_833
  MessageBox MB_OK "Driver cannot be uninstalled. $\r$\n$\r$\nBecause the current user does not have administrators privileges on this computer."
  Abort
label_833:
  MessageBox MB_YESNO|MB_ICONINFORMATION "The HUAWEI HandSet WinDriver already exist, uninstall it?" IDYES label_851 IDNO label_834
label_834:
  Push ""
  Push L
  Call :label_281
  Pop $0
  Pop $1
  Pop $2
  Pop $3
  Pop $4
  Pop $5
  Pop $6
  nsislog::Log C:\NSI_DriverInstall.log "$0/$1/$2 $4:$5:$6 user cancel uninstalled <.onInit-5>"
    ; Call Initialize_____Plugins
    ; File $PLUGINSDIR\nsislog.dll
    ; SetDetailsPrint lastused
    ; Push "$0/$1/$2 $4:$5:$6 user cancel uninstalled <.onInit-5>"
    ; Push C:\NSI_DriverInstall.log
    ; CallInstDLL $PLUGINSDIR\nsislog.dll Log
  Abort
label_851:
  ClearErrors
  ExecWait "$_2_  _?=$INSTDIR"
  IfErrors label_834 label_855
label_854:
  ExecWait "$_2_ /S _?=$INSTDIR"
label_855:
FunctionEnd


Function func_856
  UserInfo::GetAccountType
    ; Call Initialize_____Plugins
    ; AllowSkipFiles off
    ; File $PLUGINSDIR\UserInfo.dll
    ; SetDetailsPrint lastused
    ; CallInstDLL $PLUGINSDIR\UserInfo.dll GetAccountType
  Pop $1
  StrCmp $1 Admin label_864
  MessageBox MB_OK "Driver cannot be installed. $\r$\n$\r$\nBecause the current user does not have administrators privileges on this computer."
  Abort
label_864:
FunctionEnd


/*
Function Initialize_____Plugins
  SetDetailsPrint none
  StrCmp $PLUGINSDIR "" 0 label_875
  Push $0
  SetErrors
  GetTempFileName $0
  Delete $0
  CreateDirectory $0
  IfErrors label_876
  StrCpy $PLUGINSDIR $0
  Pop $0
label_875:
  Return

label_876:
  MessageBox MB_OK|MB_ICONSTOP "Error! Can't initialize plug-ins directory. Please try again later." /SD IDOK
  Quit
FunctionEnd
*/



; --------------------
; UNREFERENCED STRINGS:

/*
34 $PROGRAMFILES
38 CommonFilesDir
53 "$PROGRAMFILES\Common Files"
70 $COMMONFILES
*/
