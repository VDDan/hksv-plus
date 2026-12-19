# HKSV Plus｜HomeKit 安全錄影觸發增強

HomeKit Secure Video Trigger Enhancement for Home Assistant
讓 Home Assistant 的感應器、設備事件及自動化，成為 HomeKit 安全錄影的觸發來源。

繁體中文（主要說明）｜[English](#english-summary)

HKSV Plus 是完全在本機運作的 Home Assistant 自訂整合，
旨在擴充原生 HomeKit Bridge 的安全錄影（HKSV）觸發能力。

透過整合多個 Home Assistant 實體及自動化事件，為每台攝影機建立專屬的虛擬動作感應器（Motion Sensor），
讓錄影觸發不再侷限於攝影機自身的動作偵測功能。

沿用原生 HomeKit Bridge 與 HKSV 錄影機制，無需額外的雲端服務或獨立錄影系統。

最低支援 Home Assistant Core 2026.12。本專案不取代 HomeKit Bridge、
FFmpeg、Apple 家庭或 iCloud；是否產生 HKSV 錄影片段仍由 Apple 家庭中樞判定。

## 目前狀態

目前為早期開發預覽版，尚未完成真機驗證，請勿直接安裝到正式 HA 系統。

已完成：

- 每台所選攝影機建立一個虛擬動態二進位感應器。
- 多來源觸發多台攝影機；目前採「全部來源觸發全部攝影機」。
- `hksv_plus.trigger` 動作支援保持時間及重複觸發延長。
- 尋找配件模式的既有 HomeKit 攝影機設定項目。
- 可逆地寫入 `linked_motion_sensor` 並保留還原紀錄。
- 若使用者已另行修改設定，還原時不覆蓋該修改。
- 診斷資料排除配對密鑰等機密資訊。

尚待真機驗證：

- 既有 Apple 家庭配對、房間與自動化是否完整保留。
- 缺少原生運動感知器或原生偵測不可靠的攝影機，能否透過多來源觸發實際產生 HKSV 錄影片段。
- 各個 Home Assistant 2026.12 修補版本的相容性。

## 安全原則

HKSV Plus 保留原本 HomeKit 設定項目，只調整
`options.entity_config.<camera>.linked_motion_sensor`。寫入前記錄原值；只有
目前值仍等於 HKSV Plus 寫入值時才還原。

它不會直接編輯 `.storage/core.config_entries`、刪除 HomeKit 項目、解除 Apple
家庭配對或修改 Home Assistant Core。請勿把攝影機 IP、密碼、Token、HomeKit
配對資料或未遮蔽診斷檔提交到公開 Repo。

## 使用前提

- Home Assistant Core 2026.12 或更新版本。
- 攝影機已透過 HomeKit Bridge 以配件模式加入 Apple 家庭。
- 攝影機已啟用 HomeKit Secure Video（HKSV）。

## 手動觸發範例

```yaml
action: hksv_plus.trigger
data:
  cameras:
    - camera.test
  hold_seconds: 10
  source: manual_test
```

省略 `cameras` 會觸發全部已設定攝影機。再次觸發會延長關閉計時。虛擬感應器
成功切換只代表已送出動態訊號，仍須到 Apple 家庭時間軸確認是否真的錄影。

另見 [架構說明](docs/ARCHITECTURE.md) 與 [隔離測試計畫](docs/TEST_PLAN.md)。

## 開發與致謝

HKSV Plus 是一個獨立開源專案，透過 OpenAI ChatGPT 與 Codex 輔助開發的專案。
專案方向、功能需求及實際環境測試由專案維護者主導，AI 工具協助技術研究、程式開發、除錯及文件撰寫。
本專案為獨立開源專案，與 Home Assistant、Apple 或 OpenAI 無官方隸屬關係。


## English summary

HKSV Plus is a custom integration for Home Assistant designed to enhance HomeKit Secure Video (HKSV) through flexible, multi-source motion detection.

It combines multiple entities, device events, and automation actions into a single virtual motion sensor for each camera, using Home Assistant's built-in HomeKit Bridge.

The integration operates locally and requires Home Assistant Core 2026.12 or later.

Development Status: This project is currently in early development. Functionality and compatibility are subject to further testing.

Security and Privacy: Never include sensitive information such as credentials, access tokens, private camera addresses, or pairing data in public issue reports or logs.

## Development & Acknowledgements

HKSV Plus is a independent, AI-assisted open-source project developed with the assistance of OpenAI's ChatGPT and Codex.

Project direction, feature requirements, and real-world testing are guided by the project maintainer. AI tools assist with technical research, software development, debugging, and documentation.

This is an independent open-source project and is not officially affiliated with Home Assistant, Apple, or OpenAI.