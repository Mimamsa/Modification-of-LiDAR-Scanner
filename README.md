# Modification of LiDAR Scanner

本專案為對手持式 LiDAR 掃描器的功能改造與操作優化。

原始掃描器由 國立成功大學 彭兆仲教授實驗室於 2025 年左右開發，能夠針對大範圍真實場景進行三維掃描，並輸出高密度場景點雲資料。

本 repo 著重於提升掃描器的「單機獨立操作能力」與「現場操作便利性」，使設備不再依賴外部電腦即可完成 SLAM 啟動、停止與狀態監控。

<div class="row">
<img src="./imgs/PXL_20260316_081947077.jpg">
<img src="./imgs/PXL_20260316_081916861.jpg">
<img src="./imgs/PXL_20260316_082030472.jpg">
</div>

<style>
.row {
  display: flex;
  justify-content: center;
  align-items: center;
  height: 400px;
}
</style>
</br>

## Scanner Overview

掃描器主要由以下硬體組成：
- LiDAR: Ouster OS1 ×1
- 單板電腦: Qualcomm RB5 ×1
- 12V 電池盒 cc2
- 5208 無刷馬達 ×1
- 馬達驅動器 ×1


## Features

本 repo 提供以下功能：
1. 支援掃描器單機操作
    - 不再需要透過外部電腦、Wi-Fi 或 ADB over USB 控制 SLAM

2. GPIO 按鈕啟動 / 關閉 SLAM 演算法

3. 使用 Qualcomm RB5 板載 LED 顯示系統狀態
    - 常亮：待機
    - 呼吸燈：SLAM 運行中

4. 自動錄製 ROS bag
5. 可選擇輸出逐幀 PCD 點雲
6. 支援重力方向對齊的 S-FAST_LIO2


## System Architecture

部署後的檔案結構如下：

```
~/
├── bags/
└── csc/
    ├── fastlio.sh
    ├── save_pcds.sh
    ├── gpio_poll.py
    └── ros_settings

/etc/
└── systemd/
    └── system/
        ├── gpio-poll.service
        └── led-gpio-init.service

```

## File Description

### 1. led-gpio-init.service

功能：
- 修改 LED GPIO sysfs 權限
- 匯出 GPIO 腳位

本專案使用 GPIO 6，因此對應 sysfs GPIO 編號為：
```
1106 = 1100 + GPIO number
```


### 2. gpio-poll.service

功能：
- 載入 ROS 環境設定
- 啟動 gpio_poll.py


### 3. gpio_poll.py

功能：
- 輪詢 GPIO 開關狀態
- 啟動 / 關閉 fastlio.sh
- 控制 Qualcomm RB5 LED 狀態

LED 行為：
| 狀態 | LED |
| --- | --- |
| 待機 | 常亮 |
| SLAM 執行中 | 呼吸燈 |


### 4. fast_lio.sh

功能：
- 啟動 S-FAST_LIO2 演算法
- 輸出場景點雲
- 自動錄製 ROS bag


### 5. save_pcds.sh (Optional)

功能：
- 將每一幀點雲輸出為 .pcd
- 依照不同資料收集試驗自動重新命名資料夾


### 6. ros_settings

功能：
- source ROS 環境
- 設定 ROS 相關環境變數


## Usage

### Start Scanning

#### Step 1 — Power On

開啟：
- 單板電腦電源
- LiDAR 電源

此時 LED 應為熄滅狀態。

#### Step 2 — Wait for System Initialization

等待 Qualcomm RB5 完成開機，直到 LED 常亮。

確認以下事項：
- LiDAR 前方沒有遮擋
- 掃描器可看見開闊場景

之後等待約 5 秒，再按下 SLAM 啟動按鈕。

> [!NOTE]
> S-FAST_LIO2 預設會刪除半徑 1 公尺內的點雲。
> 若在過於狹小的空間初始化，可能導致定位異常。


#### Step 3 — IMU Initialization

若 SLAM 正常啟動，LED 將由常亮變為呼吸燈。
此時請保持掃描器靜止約 20 秒，之後再啟動 LiDAR 旋轉機構。

> [!WARNING]
> IMU 初始化期間若掃描器移動，
> 可能導致 EKF 初始化失敗與長時間漂移。


#### Step 4 — Start Mapping

完成初始化後即可開始進行場景掃描。

建議：
- 平穩移動
- 避免快速晃動
- 適度重複掃描區域以提高閉環穩定性

----

### Stop Scanning

#### Step 1 — Stop SLAM

再次按下 SLAM 啟動按鈕即可停止演算法。

LED 將由呼吸燈恢復為常亮。


#### Step 2 — Wait for Bag Saving

停止後請等待約 10 秒，避免：
- 立即關機
- 立即重新啟動掃描

否則 .bag 檔可能尚未完整寫入。

若檔案損壞，可嘗試：

```sh
rosbag fix input.bag repaired.bag
```

----

## 安裝


### 1. Hardware Installation

在 Qualcomm RB5 上安裝 GPIO 按鈕。

接線如下：

```
1.8V ----[Switch]--------[Pull-down Resistor 4.7kΩ]---- GND
                     |
                     |
                   GPIO 6
```

Qualcomm RB5 腳位定義請參考官方文件：
[Qualcomm RB5 Low Speed Expansion Connectors Documentation](https://docs.qualcomm.com/doc/80-88500-5/topic/low-speed_expansion_connectors.html)

> [!WARNING]
> Qualcomm RB5 GPIO 邏輯高電位為 1.8V。
> 請勿直接接至 5V，否則可能損壞板子。


### 2. Install systemd Services

將 systemd 服務安裝至：
```sh
/etc/systemd/system/
```

安裝並啟用：
```sh
sudo cp ./led-gpio-init.service ./gpio-poll.service /etc/systemd/system/

sudo systemctl daemon-reexec
sudo systemctl daemon-reload

sudo systemctl enable led-gpio-init.service
sudo systemctl start led-gpio-init.service

sudo systemctl enable gpio-poll.service
sudo systemctl start gpio-poll.service
```

建議重新開機一次。

原因：部分 sysfs 權限只有在 multi-user environment 初始化之前才能正確修改。


### 3. Install SLAM System

下載並編譯： [S-FAST-LIO2 - github/Mimamsa](https://github.com/Mimamsa/S-FAST_LIO.git)

放置於：
```sh
~/LIO_ws/src
```

編譯：
```sh
catkin_make --only-pkg-with-deps sfast_lio
```

本 repo 使用的 S-FAST_LIO2 版本額外支援：
- 場景點雲 Z 軸負方向對齊重力方向


## Uninstallation

移除 systemd 服務：

```sh
sudo systemctl stop led-gpio-init.service
sudo systemctl disable led-gpio-init.service

sudo systemctl stop gpio-poll.service
sudo systemctl disable gpio-poll.service

sudo rm /etc/systemd/system/led-gpio-init.service
sudo rm /etc/systemd/system/gpio-poll.service

sudo systemctl daemon-reload
sudo systemctl reset-failed
```


## Future Works

1. 所有檔案內的路徑與 IP 位址等等的值並沒有被很好地參數化，若要修改的話需要每個檔案都進行修改。將來可優先從這點開始改進。

2. gpio_poll.py 沒辦法很完美地管理 SLAM 系統的狀態，導致使用者需要在心中讀秒作為緩衝。將來可以透過確認 ROS 標題內訊息的方式來確定 SLAM 系統的狀態。


## License

本專案僅作研究與學術用途。
若需商業使用，請先聯繫原始掃描器開發單位。
