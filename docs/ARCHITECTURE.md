# 設計と移行
## 目標ディレクトリ
```
CharacterExplorer/
  AGENTS.md README.md ROADMAP.md .gitignore
  src/                 # GUI/CLI/共通エンジン
  defaults/            # 公開用スキーマ・汎用設定例
  tests/               # GPU不要の単体・統合テスト
  docs/
  local/               # Git管理外
    config.json
    prompts/
    workflows/
    pose_presets.json
    experiments/
    evolution/
    settings_backups/
```
Checkpoint/LoRA/VAE/ControlNetはComfyUIのモデルディレクトリに置く。モデルの名称・ライセンス・ハッシュはローカル実験データに記録する。

## モジュール境界
- asset type: character, sword, gun, shield, accessory
- style: normal, chibi4, pixel
- character genes: appearance, body, clothing, mechanical anatomy, pose
- equipment genes: type, geometry, material, color, quality, style
- workflow adapter: style/asset別のComfyUI APIワークフローを選ぶ。ノードID固定を避ける。
- plan: 固定/ランダム/進化、seed、バリデーション、プロンプト組立。
- persistence: 実験メタデータ、画像、評価、親子関係。
- GUI/CLI: 同じplanとadapterを呼ぶ。

## 設定の解決
公開default → localの明示的override → GUI/CLIの一時設定 → 遺伝子抽選と整合性チェック → 共通安全制約 → 実行計画を保存。
配列は暗黙マージせず、置換/追加/削除を明示する。安全制約は解除しない。未知のキーや不正な範囲は警告/エラーとする。
衣装品質と露出、機械度と部位数、性別表現と体形は別変数とする。存在しない部位の姿勢・装備は無効化する。

## v0.4.5移行手順（未実装）
1. 現在動作するフォルダをバックアップし、別の場所にGit cloneする。
2. 配布済み v0.4 本体 + v0.4.4パッチとPC上のコードを比較。個人プロンプトはアップロードせず、構造だけを確認する。
3. コードのみレビューしてsrcへ移し、パス解決を一元化。既存 root の config.json、prompts、GameAsset_SDXL_api.json、pose_presets.json、experiments、evolution、settings_backups をlocalへ非破壊コピーする。
4. 移行先が存在する場合はスキップし競合を報告。元データは削除しない。
5. git check-ignore、git status、staged diffで非公開データ除外を確認する。
6. GUI/CLIのdry-run、旧評価読み込み、プリセット保存を試験。Windows/GPUで少数生成してから切り替える。

## テスト方針
GPUなし: 設定スキーマ、範囲、乱数再現、旧データ互換、全組合せの矛盾チェック、API模擬、移行の冪等性、GUIイベント。
GPUあり: 各画風・素材種別で少数生成し、品質・姿勢・色・装備整合・VRAMを確認する。出力検査と不適切画像隔離は将来機能。
