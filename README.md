# CharacterExplorer v0.8.1
ComfyUIを利用するゲーム素材の探索・評価・進化・制作ツール。Windows 11 / Python 3.11を基準とする。

## 新規利用（旧データ不要）
```powershell
git clone https://github.com/memem47/CharacterExplorer.git
cd CharacterExplorer
python tools/init_local.py --checkpoint "animagine-xl-4.0-opt.safetensors"
python explorer.py --dry-run --count 3
```
既にclone済みならgit pullのみ。初期化はlocal/config.jsonがない場合だけ実行。ComfyUI起動後にstart.bat。
設定の不足キーは標準設定からメモリ上で補完する。遺伝子のmode付き設定と配列は丸ごと置換し、既存ファイルは変更しない。プロンプトはローカルファイル優先、なければ標準例を利用。差分確認は `python tools/check_settings.py`。GUIで保存すると実効設定がlocalに保存される。

## 既存環境から移行
ComfyUIや旧フォルダは削除しない。旧GUIを終了し、別フォルダにcloneする。
```powershell
git clone https://github.com/memem47/CharacterExplorer.git
cd CharacterExplorer
python tools/migrate.py "C:\\path\\to\\old\\CharacterExplorer"
python -m unittest discover -s tests -v
python explorer.py --dry-run --count 3 --quality standard
```
旧データはlocal/へコピーし、既存ファイルは上書きしない。パスは実際の旧フォルダに変更する。移行後はComfyUI起動、start.batでGUI起動。旧フォルダは実機確認まで残す。
新規利用は `python tools/init_local.py --checkpoint "インストール済みモデル名.safetensors"` 。標準例は個人プロンプトではない。

## 設定画面（v0.7.3）
かんたん設定は廃止。全8タブを常時表示し、個々の設定を直接収集する。基本・探索で数値遺伝子、生成対象・画風で素材種類、遺伝子候補で衣装・外観、姿勢・プリセットで全身姿勢と独立姿勢、機械化・身体構造で部位設定、生成モデル・画質で画質を指定する。全身姿勢がindependent以外なら独立姿勢を使用しない。衣装legacyのみ露出度、部位別機械化OFFのみ全身機械度を適用する。既存local設定は変更しない。以前かんたん設定で保存した値は個別設定として残る。

## 外観遺伝子（R04/R05）
GUIの基本・探索に性別表現0〜100（固定/範囲抽選）、遺伝子候補に肌色・目色・体形を追加。髪色・衣装色・髪型は従来どおり。数値は9段階のプロンプト帯に変換し、画像の連続変化は保証しない。成人の非性的なキャラクターを対象とする。
```powershell
python explorer.py --dry-run --count 5 --gender-low 50 --gender-high 50 --skincolors deep --eyecolors green --bodytypes broad
```
旧local設定の不足項目は標準例で補完する。装備生成と画風は生成対象・画風タブで設定する。

## 衣装・装備品質・表現（R07/R09）
基本・探索タブに装備品質0〜100、遺伝子候補タブに衣装種類を追加。legacyは従来の露出度による衣装選択、その他の衣装は露出度の指定を使用しない。base_suitは不透明な標準素体スーツで品質指定を適用しない。画質と装備品質は別の設定。表現モードは廃止し、姿勢・衣装を直接選択する。共通の安全制約は維持する。実際の出力内容は未検証。
```powershell
python explorer.py --dry-run --count 3 --outfits combat --gear-low 80 --gear-high 100
python explorer.py --count 10 --outfits salvaged civilian
```

## 部位別機械化（R08）
「機械化・身体構造」タブを有効化すると全体機械度に代わり6部位の機械度、身体形態、腕脚の本数、首・頭部を固定/抽選する。異形は非生物の機械として扱い、浮遊型は脚なし、多脚型は最低4脚。抽選値と実効値を両方保存する。ロボット型では人間用の髪・肌・衣装・性別表現を適用しない。姿勢は存在部位に合わせて一部省略する。プロンプト制御であり本数の厳密な生成は保証しない。
```powershell
python explorer.py --dry-run --count 3 --anatomy-form robot --anatomy-arms 4
python explorer.py --count 10 --anatomy-form walker --anatomy-legs 6
python explorer.py --count 10 --anatomy-form drone --anatomy-arms 0 --anatomy-head absent
```

## 姿勢方式の選択（v0.7.6）
姿勢・プリセットタブに旧pose候補を移動。上部ラジオボタンで旧ポーズ候補・全身姿勢ライブラリ・部位別姿勢のいずれかを選択し、該当する編集欄のみ表示する。各方式の候補は保持し、生成には選択中の方式だけ適用する。旧設定がindependentと全身姿勢の混合だった場合は全身姿勢を初期選択し、画面に案内する。保存するまでlocal設定は変更しない。CLIの旧指定は維持する。

## 独立姿勢の拡張（v0.7.4）
姿勢・プリセットで「ダイナミック・ランダム」「全候補・ランダム」「優雅・ランダム」を選び適用すると、advancedとindependentを明示的に選び、各軸の候補を設定する。手動設定も従来どおり可能。各リストは日本語表示と全選択/全解除付き。動的度70〜100、左右対称度10〜45のダイナミックプリセットでは、跳躍・蹴り・疾走・踏み込み等を抽選する。脚の支持状態と重心、非対称動作と対称度の衝突を生成時に補正し、原遺伝子とeffective_poseを保存する。頭身・関節の正確さはモデル依存。既存の候補やプリセットを自動変更しない。

## 全身姿勢ライブラリ（R06/R09）
姿勢・プリセットタブに40種類の全身姿勢を追加。independentを選ぶと従来の独立姿勢遺伝子を使用する。全身姿勢を選ぶと旧姿勢指定を置換する。日常・ファッション・戦闘の候補を直接選択できる。表現モードによる抽選制限は廃止。成人の非露骨なファッションと非グロテスクな戦闘表現に限定する。異形機械では全身姿勢を機械向けの動きに置換する。
```powershell
python explorer.py --dry-run --count 3 --action-poses runway editorial
python explorer.py --count 20 --action-poses kick dodge block charge
```

## 装備と画風（R02/R03）
生成対象・画風タブでキャラクター、剣、銃、盾、アクセサリを選択。装備ごとに形状・色・材質・装備品質を固定または抽選する。装備は人間用の遺伝子を使用しない。進化探索の親は同じ生成対象と画風に限定する。
画風はnormal、chibi4、pixel。既定の装備解像度は1024/832/512の正方形、キャラはnormalが従来設定、chibi4が832×1024、pixelが512×768。画質プリセットを後から適用する。pixelはドット絵風のプロンプト生成であり、厳密なピクセルグリッドやパレット制限は未実装。4頭身でも非性的な姿勢候補を直接選択できる。
local/config.json の asset_workflows に "sword:pixel": "workflows/custom.json" のように登録すると、対象別のAPIワークフローを利用できる（既存のノードID契約に従う）。
```powershell
python explorer.py --dry-run --count 2 --asset-type sword --asset-shapes straight curved --asset-colors gold silver
python explorer.py --count 10 --asset-type shield --art-style pixel
python explorer.py --count 10 --asset-type character --art-style chibi4
```

## 画質（R10）
二段階生成は廃止し、従来の単段生成に復帰。標準832×1216/28 Stepsの場合、low=640×936/16、high=1024×1496/44、ultra=1280×1872/60。標準はローカル設定維持。quality_presetsで調整可能。旧refinement_presetsとexpressionは無視し、GUI保存時に削除する。旧CLI --expression は互換性のため受理するが効果はない。既存の画像・記録・ワークフローは変更しない。
```powershell
python explorer.py --dry-run --count 1 --quality ultra
python explorer.py --count 20 --quality low
```

## 途中終了（v0.7.7）
ランダム生成・進化探索の実行中に下部の「途中終了」を押すと、現在ComfyUIに送信済みの1枚を保存した後、次の画像を送信せず終了する。計画作成中の停止要求では、再開用の全計画を保存してから終了する。未送信の計画はcancelledとして残し、生成済み画像・JSON・CSV・ギャラリーは維持する。ComfyUI全体のinterruptは使用しないため他のクライアントの処理を中断しない。通信異常やタイムアウト時は従来のエラー処理を行う。停止完了後に再生成可能。「生成再開」で未完了実験を選択し、保存済みSeed・遺伝子・API条件で未生成分だけ実行する。完了済み画像・評価・CSVを保持する。送信済みIDは履歴またはキューを確認し、結果不明の場合は重複防止のため停止する。計画作成途中で終了した旧実験は再開対象外。別のプロセスで同一実験を実行中に再開しないこと。

## ロードマップ
GUIのロードマップタブはv0.7.10.1で廃止。開発計画・進捗は引き続き [ROADMAP.md](ROADMAP.md) で管理する。

## 段階選択とプロンプト確認（v0.7.9）
基本・探索の露出度/機械度/性別表現/装備品質、動的度/対称度、部位機械化、装備単体品質を段階名の固定/複数候補抽選に変更。各JSONの配列にnameを追加し、min/maxは旧設定互換と補正のため保持する。全範囲を重複なく分割すれば段階数は自由。旧JSONにnameがなければ範囲名を表示。旧数値設定は重なる段階に変換し、抽選は段階ごとに均等。内部遺伝子は代表数値を保持する。旧CLIの明示範囲は整数抽選を維持する。独立姿勢の候補・日本語名・数値帯・条件別タグをindependent_pose.jsonへ外部化。補正ロジックはPythonに残す。プロンプト・詳細JSONの確認ボタンはAPI送信せず抽選例と追加/削除履歴を表示。生成記録にもprompt_traceを保存する。履歴は処理段階単位であり、同一タグの複数出所を完全に区別するものではない。既存localの定義を優先する。

## 開発
- [要求仕様](docs/REQUIREMENTS.md)
- [設計・移行方針](docs/ARCHITECTURE.md)
- [ロードマップ](ROADMAP.md)
- [開発ルール](AGENTS.md)

Pythonコードはsrc/、汎用初期設定はdefaults/、個人設定・画像・評価・ログ・実ワークフローはlocal/。モデルはComfyUI側。更新はgit pull。v0.4.5は配布済みv0.4.4を移植したもの。Linuxでの単体テスト5件、Tkinter仮想ディスプレイでの画質選択とDry-runを確認。Windows/GPUは未検証。

## プロンプト設定の初期化
旧設定との不整合で起動できない場合、GUIを終了し `python tools/reset_prompt_settings.py` を実行する。旧プロンプト、姿勢プリセット、設定をsettings_backupsに退避し、標準の遺伝子選択へ戻す。画像・評価・実験・モデルワークフロー・画質設定は維持する。実行は明示操作のみ。

## ドット絵素材変換（v0.7.10）
初回のみ `python -m pip install -r requirements-pixel.txt`。画像・評価タブで画像を選択し「ドット絵変換」。横・縦8〜512ドット、最大2〜256色、プレビュー倍率1〜8、ディザリング有無を指定。縦横比を保持してBOX縮小、透明度を二値化し、可視画素だけからパレットを生成する。余白は透明。元画像の背景自体は除去しない。`local/pixel_exports/` にsprite.png（原寸）、preview.png（最近傍拡大）、export.jsonを新規保存する。元画像と評価は変更しない。CLI例: `python src/pixel_export.py local/experiments/RUN/0001.png --output local/pixel_exports --width 64 --height 96 --colors 32 --scale 4`。画風pixelの生成そのものとは別工程で、どの画風の画像も変換可能。

## 数値範囲不要の段階定義（v0.7.10.2）
露出度・全身機械度・性別表現・装備品質はnameとプロンプトだけで定義し、新規遺伝子は名前を直接抽選・保存する。旧min/max付き定義も利用可能。旧数値CLI・設定は内部範囲で互換変換する（標準名・順序が一致する場合は旧区間、独自定義は配列順で自動配分）。部位機械化・動的度・対称度は補正のため内部数値を維持するが、min/maxを全候補から省略すれば自動配分する。部位機械化の先頭は生体、末尾は完全機械、中間を含む3段階以上とする。旧ファイルと新ファイルは混在可能だが同一配列内でmin/maxの有無を混在させない。名前は一意。追加候補はGUIで選択する。既存localファイルは上書きしない。名前を削除・変更した場合は保存済み選択も合わせて変更する。

## 候補の不整合修復（v0.7.10.3）
GUI起動時・定義JSON適用時に選択候補を現在の定義と照合する。存在する候補は保持し、すべて失われた場合は現在の全候補をrandomに設定して警告する。変更はメモリ上のみで、設定保存まではファイルを書き換えない。ローカルプロンプト・生成済み画像・評価は削除しない。CLIは従来の厳密検証を維持する。

## 動的度と対称度（v0.7.10.4）
independent_pose.jsonのdynamic/symmetryからmin/maxを削除。動的度は静止・自然・軽い動作・動的・激しい動作・最大動作の6段階で、直立や戦闘態勢を指定しない。旧名「表現豊か」「戦闘準備」はaliasesで読み替える。旧数値プリセットと矛盾補正のため、内部数値は配列順から自動配分する（標準対称度の旧区間は維持）。跳躍・疾走・蹴り・着地では実効動的度を61以上に補正し、原遺伝子は保持する。conditionalのfloating_dynamic/stableは脚なし機械の動的度を置換、nonstanding_dynamic/stableは旧定義に立ち姿タグがある場合のみ置換、handsは両手可視の補助指定。ローカル定義は上書きしない。

## JSON文法エラーの診断（v0.7.10.5）
設定・プロンプトの読み込みエラーにはファイル名、行、列を表示する。`python tools/check_json.py` でlocalとdefaultsの設定・プロンプト・ワークフローのJSON文法をまとめて確認できる。生成画像、実験記録、定義ファイルは変更しない。文法検査は候補の整合性やスキーマの検査とは別。

## 大量画像の閲覧・評価（v0.8.0）
画像・評価タブは24枚/ページのサムネイル一覧と選択画像の詳細表示。評価・対象・画風・実験名/ラベルで絞り込み、評価順・新旧順で並べる。一覧をクリック後、1〜5で評価、左右で前後、上下で4枚移動。評価後に次へを選択可能。未評価のみ表示では評価済み画像を除外し次の未評価画像を表示する。評価時は既存のrate関数を使い、全実験の再読み込みは行わない。画像キャッシュ上限64件。PillowがなければTk標準PNG読込にフォールバック。更新ボタンまたは生成終了で実験一覧を再読込。元画像、プロンプト定義、生成再開計画は変更しない。複数画像の並列比較、品質検査、統計は後続段階。

## 年齢・頭身遺伝子（v0.8.0.1）
遺伝子候補タブに成人年齢層（20代〜80代以上、指定なし）と2〜10頭身（画風に従うを含む）を追加。固定・複数候補の均等抽選。defaults/prompts/age.json、head_ratio.jsonをlocal/promptsへコピーして編集可能。min/max不要。初期値は指定なし/画風に従うで旧生成条件を維持。通常・ドット絵画風では頭身候補を適用、4頭身画風は従来の4頭身指定を優先する。完全機械形態・機械頭部では両遺伝子を非適用。装備単体には非適用。成人の非性的な表現を対象とし、年齢・頭身はプロンプトによる誘導で厳密な計測値ではない。CLI: --ages、--head_ratios。保存済み計画は変更しない。

## 操作ボタンの表示修正（v0.8.0.2）
操作ボタンと状態表示をNotebookより先に確保する固定フッターへ配置し、3列2行に整理。遺伝子候補タブに縦スクロールを追加。年齢・頭身を含む候補が増えても下部の生成操作を押し出さない構成にする。生成処理や設定は変更しない。

## 比較・出力検査・再開の保護（v0.8.1）
画像・評価で2〜4枚を比較に追加し、画像・遺伝子・Positive Promptを並べて確認。絞込画像を検査ではPillowによるPNG読込、寸法不一致、完全透明、ほぼ単色、同一ファイルSHA256を調査する。検査は別スレッドで実行し評価や画像を変更しない。人体や美的品質は未判定。生成と再開は実験単位の排他ロック、JSONの原子的置換、PNGの上書き防止を追加。PNGの公開にはハードリンク対応ファイルシステム（通常のNTFS等）が必要。異常終了でロックが残った場合は他プロセスが実行中でないことを確認してから削除する。画像保存とメタデータ保存の間の異常終了は従来どおり手動確認が必要。

## ギャラリー拡大・ドット絵同時表示（v0.8.1.1）
選択画像の原画とドット絵を並べて表示。表示領域に合わせた100%を基準に25〜400%の拡大縮小、マウスホイール、ドラッグ移動、スクロールバーに対応。ドット絵の解像度と色数を変更可能。Pillowで別スレッド変換し、選択の連打は最新の待機要求だけを処理する。メモリ上のプレビューのみでファイル保存しない。従来のドット絵変換ボタンで明示保存。Pillow未導入時は原画のTk表示にフォールバック（倍率は整数縮小のみ）。インストール: python -m pip install -r requirements-pixel.txt。
