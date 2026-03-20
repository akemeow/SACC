# SACC — Stand Alone Camera Controller

Raspberry Piに接続したUVCカメラをMacから制御するシステムです。

## システム構成

```
Mac（制御アプリ）
  └─ HTTP（REST API）─ Raspberry Pi
                         └─ UVCカメラ（Arducam / OBSBOT等）
                         └─ SRT配信 → OBS / カスタムアプリ
```

## Mac側インストール

```bash
curl -fsSL https://raw.githubusercontent.com/akemeow/SACC/main/install.sh | bash
```

### 起動方法
```bash
bash ~/SACC/start.sh
```

## Raspberry Pi セットアップ

```bash
scp ~/SACC/pi_camera_server.py pi@<PiのIP>:~/
scp ~/SACC/setup_pi.sh pi@<PiのIP>:~/
ssh pi@<PiのIP> 'bash setup_pi.sh'
```

## 使い方

1. PiとMacを同じLANに接続
2. アプリを起動
3. カメラを選択してURLを設定
4. **PING** で接続確認
5. **START** でSRT配信開始
6. OBSで `srt://<PiのIP>:8090?mode=caller&latency=80` に接続

## SRT接続情報

| 項目 | 値 |
|---|---|
| モード | Pi = Listener、OBS = Caller |
| デフォルトポート | 8090 |
| レイテンシー | 80ms |
| エンコード | H.264 |
