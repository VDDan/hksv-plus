# HKSV Plus 隔離測試計畫

請勿一開始就在正式 Home Assistant 系統測試。第一次真機驗證只使用一台非關鍵
測試攝影機及獨立的 HomeKit 配件項目。

## 測試前記錄

- Home Assistant Core 完整版本。
- 攝影機 entity ID 與 IP（只留在私人測試表，不提交公開 Repo）。
- 攝影機整合及串流來源類型。
- HomeKit 設定項目 ID、名稱、連接埠、模式及包含實體。
- Apple 家庭目前的即時影像、HKSV 選項及錄影狀態。
- 現有 `camera_mode`、`video_codec` 與 linked motion 設定。
- 一個外部動態感應器及一條可移除的 Apple 家庭測試自動化。

不得把 HomeKit 配對狀態、Token、攝影機密碼或私人 IP 放進 Issue、診斷附件或
Git Repository。

## 關卡一：只測虛擬感應器

1. 安裝 HKSV Plus，關閉「自動綁定」。
2. 只選測試攝影機及一個安全的觸發實體。
3. 確認只出現一個 `binary_sensor.hksv_plus_*_motion`。
4. 呼叫 `hksv_plus.trigger`，保持 10 秒。
5. 確認 `off → on → off`，重複呼叫會延長開啟時間。
6. 重新啟動 HA，確認啟動後為 `off` 且沒有假事件。

## 關卡二：可還原的 HomeKit 綁定

1. 備份 HA，匯出已遮蔽機密的 HomeKit 診斷資料。
2. 確認攝影機已是介面管理的配件模式，而且 HKSV 已啟用。
3. 開啟 HKSV Plus 自動綁定，不得解除配對或刪除項目。
4. 確認 Apple 家庭保留配對、房間、名稱、錄影設定、即時影像及測試自動化。
5. 觸發動態並確認真的產生 HKSV 片段。
6. 執行 `hksv_plus.restore_original`，確認原設定恢復且配對仍在。

若攝影機變成新配件、配對消失、HomeKit 項目 ID 改變或自動化被移除，立即停止並
由備份回復。

## 關卡三：多來源

分別測試攝影機動態偵測、外部感應器、設備事件、燈具狀態及手動觸發，並驗證重複事件與多來源同時觸發的處理機制。

分別記錄事件接收、虛擬感應器狀態切換、HomeKit 錄影請求及錄影片段產生的時間，評估觸發延遲、錄影成功率、系統穩定性及資源使用情況。

## English summary

Start with automatic binding disabled and prove the virtual sensor first. Then
test reversible binding on one non-critical camera. Stop if accessory identity,
pairing, automations, or the HomeKit config-entry ID changes.
