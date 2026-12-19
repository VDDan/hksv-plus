# HKSV Plus｜HomeKit 安全錄影觸發增強

HomeKit Secure Video Trigger Enhancement for Home Assistant

讓 Home Assistant 的感應器、設備事件及自動化，成為 HomeKit 安全錄影的觸發來源。

繁體中文（主要說明）｜[English](README.en.md)

HKSV Plus 是完全在本機運作的 Home Assistant 自訂整合。它接收多個 HA
實體或自動化事件，為每台攝影機建立虛擬動態二進位感應器，再銜接內建
HomeKit Bridge 的 HKSV 功能。

最低支援 Home Assistant Core 2026.12。本專案不取代 HomeKit Bridge、影像串流、
Apple 家庭或 iCloud。是否保留錄影片段仍由 Apple 家庭中樞依照畫面內容與
使用者的 HKSV 設定判斷。

## 已驗證與待測

已完成單台攝影機真機驗證：

- 不需重新配對，Apple 家庭中的房間與既有自動化可保留。
- 外部人體感應器、門窗感應器、燈具及手動操作均可喚醒 HKSV。
- 重複觸發會延長虛擬動態訊號。
- 畫面有可辨識活動時能產生 HKSV 錄影片段。
- 畫面沒有明顯活動時，Apple 可能捨棄片段；這是正常的 HKSV 判斷。
- 還原原始連結成功，但 Apple 可能同時清除該攝影機既有的 HKSV 錄影片段。

多攝影機條目已完成程式與自動化測試，但仍待真機驗證。不同 Home Assistant
2026.12 修補版本由 CI 持續檢查。

## 安裝

1. 在 HACS／Marketplace 加入自訂 Repository：
   https://github.com/VDDan/hksv-plus
2. 類別選擇「整合」，安裝 HKSV Plus。
3. 重新啟動 Home Assistant。
4. 前往「設定 → 裝置與服務 → 新增整合」，搜尋 HKSV Plus。
5. 建議第一次先關閉「連接 Apple 家庭錄影」，確認虛擬動態感應器能正常
   off → on → off，再開啟連接。

攝影機必須已由介面建立成獨立的 HomeKit 配件，並已開啟 HKSV。建立及配對
攝影機由內建 HomeKit Bridge 負責，HKSV Plus 不另外建立一套配對流程。

## 一台攝影機一個條目

每次新增 HKSV Plus 只選一台攝影機，條目會直接使用攝影機名稱，例如
「客廳攝影機 · HKSV Plus」。要加入第二台攝影機，只要再次新增整合。

每台攝影機可以建立多個「錄影條件」。每個條件可自行命名，並選擇：

- 發生什麼事時要通知攝影機。
- 什麼時候通知攝影機。
- 是否使用這個錄影條件。

| 畫面選項 | 行為 |
|---|---|
| 自動判斷（建議） | 人體感應器、燈及開關在開啟時通知；按鈕、事件及一般感測器有變化時通知 |
| 開啟時 | 新狀態為 on |
| 關閉時 | 新狀態為 off |
| 狀態有變化時 | 狀態改變即通知 |
| 變成指定狀態時 | 新狀態等於使用者填寫的內容 |

所有選項都會忽略新的 unknown 與 unavailable。同一感應器要通知多台攝影機時，
分別把它加入那些攝影機的錄影條件即可。

按下 Home Assistant 的 Button 實體時，其狀態會更新成最近按下時間，因此
button.pet_food_out 這類餵食操作可使用「自動判斷」立即通知。這表示已送出
按鈕操作，不代表 HKSV Plus 能確認飼料確實掉出。

舊版單攝影機設定升級後，會自動轉成該攝影機的「預設錄影條件」。

## 手動操作

在「開發者工具 → 操作」可直接指定攝影機：

~~~yaml
action: hksv_plus.trigger
data:
  cameras:
    - camera.test
  hold_seconds: 10
  source: manual_test
~~~

也可以啟動同名的錄影條件：

~~~yaml
action: hksv_plus.trigger_rule
data:
  rule: 貓咪出糧
  source: feeder_button
~~~

再次觸發會重新計時。預設 10 秒只控制虛擬動態訊號，實際 HKSV 片段長度由
Apple 決定。

## 還原、刪除與警告

執行還原時必須勾選／填入 confirm: true：

~~~yaml
action: hksv_plus.restore_original
data:
  confirm: true
~~~

中斷 Apple 家庭連接或刪除該攝影機的 HKSV Plus 條目，都可能讓 Apple
清除該攝影機既有的 HKSV 錄影片段。刪除錄影條件不會中斷連接。刪除條目時
HKSV Plus 會嘗試自動
還原原始 HomeKit 連結並移除虛擬感應器；如果 HomeKit 設定在此期間被其他人
修改，為避免覆蓋使用者變更，還原會停止並在「設定 → 系統 → 日誌」留下紀錄。

## 隱私與安全

HKSV Plus 不傳輸影像、不使用外部雲端，也不修改 Home Assistant Core。診斷
資料會匿名化攝影機、事件或裝置、錄影條件名稱與 HomeKit 項目，不包含 IP、Token、
密碼或配對資料。請勿把未遮蔽的私人設定提交至公開 Issue。

另見 [架構說明](docs/ARCHITECTURE.md) 與 [隔離測試計畫](docs/TEST_PLAN.md)。

