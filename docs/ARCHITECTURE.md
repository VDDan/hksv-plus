# HKSV Plus 架構說明

## 資料流程

```text
HA 實體與自動化動作
        ↓
HKSV Plus 觸發引擎
        ↓
每台攝影機各一個虛擬 binary_sensor
        ↓
內建 HomeKit 的 linked_motion_sensor
        ↓
Apple 家庭中樞／HKSV
```

本整合不傳送攝影機影像。串流與錄影傳輸仍由 Home Assistant Core 內建 HomeKit
整合處理，因此不需修改 Core，也不依賴外部雲端服務。

## 綁定條件

- 只處理由 HA 介面管理的 HomeKit 設定項目。
- 項目必須是配件模式，而且只包含一台所選攝影機。
- `camera_mode` 必須已是 `secure_video`。
- 綁定前，虛擬感應器必須已建立並可用。
- 複製完整 options 後只修改一個巢狀欄位。
- 更新 HomeKit 項目前先保存還原快照。
- 只有目前值仍是 HKSV Plus 所套用的值時才允許還原。
- 不要求解除或重新配對；重新載入由內建 HomeKit 整合管理。

## 目前觸發規則

0.1 開發版採全對全規則：每個來源都會觸發每台攝影機。二進位感應器、燈具、
開關及 input_boolean 只在切換為 `on` 時觸發；事件、按鈕與一般 sensor 在狀態值
真正改變時觸發。`unknown` 與 `unavailable` 不觸發。輸出的虛擬感應器不能當
輸入來源，以避免回授循環。

下一階段將加入具名規則、每條規則獨立的來源與攝影機、條件、延時、冷卻時間及
重複策略，而不改變 HomeKit 綁定層。

## English summary

The integration never transports video. It creates one virtual motion sensor
per camera and safely links it to the built-in HomeKit config entry. Binding is
journaled and conflict-aware. Version 0.1 uses an all-to-all rule.
