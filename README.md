# CharacterExplorer v0.7.4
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
かんたん設定は廃止。全8タブを常時表示し、個々の設定を直接収集する。基本・探索で表現モードと数値遺伝子、生成対象・画風で素材種類、遺伝子候補で衣装・外観、姿勢・プリセットで全身姿勢と独立姿勢、機械化・身体構造で部位設定、生成モデル・画質で二段階画質を指定する。全身姿勢がindependent以外なら独立姿勢を使用しない。衣装legacyのみ露出度、部位別機械化OFFのみ全身機械度を適用する。既存local設定は変更しない。以前かんたん設定で保存した値は個別設定として残る。

## 外観遺伝子（R04/R05）
GUIの基本・探索に性別表現0〜100（固定/範囲抽選）、遺伝子候補に肌色・目色・体形を追加。髪色・衣装色・髪型は従来どおり。数値は9段階のプロンプト帯に変換し、画像の連続変化は保証しない。成人の非性的なキャラクターを対象とする。
```powershell
python explorer.py --dry-run --count 5 --gender-low 50 --gender-high 50 --skincolors deep --eyecolors green --bodytypes broad
```
旧local設定の不足項目は標準例で補完する。装備生成と画風は生成対象・画風タブで設定する。

## 衣装・装備品質・表現（R07/R09）
基本・探索タブに装備品質0〜100と表現モード、遺伝子候補タブに衣装種類を追加。legacyは従来の露出度による衣装選択、その他の衣装は露出度の指定を使用しない。base_suitは不透明な標準素体スーツで品質指定を適用しない。画質と装備品質は別の設定。表現モードは固定で標準または成人向け非露骨なファッション。安全制約はどちらも維持する。実際の出力内容は未検証。
```powershell
python explorer.py --dry-run --count 3 --outfits combat --gear-low 80 --gear-high 100
python explorer.py --count 10 --outfits salvaged civilian --expression standard
```

## 部位別機械化（R08）
「機械化・身体構造」タブを有効化すると全体機械度に代わり6部位の機械度、身体形態、腕脚の本数、首・頭部を固定/抽選する。異形は非生物の機械として扱い、浮遊型は脚なし、多脚型は最低4脚。抽選値と実効値を両方保存する。ロボット型では人間用の髪・肌・衣装・性別表現を適用しない。姿勢は存在部位に合わせて一部省略する。プロンプト制御であり本数の厳密な生成は保証しない。
```powershell
python explorer.py --dry-run --count 3 --anatomy-form robot --anatomy-arms 4
python explorer.py --count 10 --anatomy-form walker --anatomy-legs 6
python explorer.py --count 10 --anatomy-form drone --anatomy-arms 0 --anatomy-head absent
```

## 独立姿勢の拡張（v0.7.4）
姿勢・プリセットで「ダイナミック・ランダム」「全候補・ランダム」「優雅・ランダム」を選び適用すると、advancedとindependentを明示的に選び、各軸の候補を設定する。手動設定も従来どおり可能。各リストは日本語表示と全選択/全解除付き。動的度70〜100、左右対称度10〜45のダイナミックプリセットでは、跳躍・蹴り・疾走・踏み込み等を抽選する。脚の支持状態と重心、非対称動作と対称度の衝突を生成時に補正し、原遺伝子とeffective_poseを保存する。頭身・関節の正確さはモデル依存。既存の候補やプリセットを自動変更しない。

## 全身姿勢ライブラリ（R06/R09）
姿勢・プリセットタブに40種類の全身姿勢を追加。independentを選ぶと従来の独立姿勢遺伝子を使用する。全身姿勢を選ぶと旧姿勢指定を置換する。表現モード standard は日常・戦闘、fashion は日常・ファッション・戦闘、combat は日常・戦闘から選択可能。候補は生成計画時に絞り込み、全候補が不適合ならエラー。成人の非露骨なファッションと非グロテスクな戦闘表現に限定する。異形機械では全身姿勢を機械向けの動きに置換する。
```powershell
python explorer.py --dry-run --count 3 --action-poses runway editorial --expression fashion
python explorer.py --count 20 --action-poses kick dodge block charge --expression combat
```

## 装備と画風（R02/R03）
生成対象・画風タブでキャラクター、剣、銃、盾、アクセサリを選択。装備ごとに形状・色・材質・装備品質を固定または抽選する。装備は人間用の遺伝子を使用しない。進化探索の親は同じ生成対象と画風に限定する。
画風はnormal、chibi4、pixel。既定の装備解像度は1024/832/512の正方形、キャラはnormalが従来設定、chibi4が832×1024、pixelが512×768。画質プリセットを後から適用する。pixelはドット絵風のプロンプト生成であり、厳密なピクセルグリッドやパレット制限は未実装。4頭身のファッション指定は標準表現に制限する。
local/config.json の asset_workflows に "sword:pixel": "workflows/custom.json" のように登録すると、対象別のAPIワークフローを利用できる（既存のノードID契約に従う）。
```powershell
python explorer.py --dry-run --count 2 --asset-type sword --asset-shapes straight curved --asset-colors gold silver
python explorer.py --count 10 --asset-type shield --art-style pixel
python explorer.py --count 10 --asset-type character --art-style chibi4
```

## 画質（R10）
低品質・標準は従来どおり。高品質・最高品質は標準解像度で構図を生成し、LatentUpscale(bislerp)で1.5倍/2倍に拡大してKSamplerで20/30 Steps、Denoise 0.25/0.30の精細化を行う。標準832×1216なら最終1248×1824/1664×2432。画風別の標準サイズから拡大し、初期Stepsは標準設定を維持。追加モデルやカスタムノードは不要な構成。local/config.json の refinement_presets で調整可能。旧quality_presets.high/ultraは使用しない。生成JSONに初期/最終解像度と二段階条件を保存。元ワークフローは上書きしない。標準ノード接続以外のカスタムワークフローはエラーにする。頭身の完全固定は保証しない。VRAM不足に注意し、最初は1枚で検証する。
```powershell
python explorer.py --dry-run --count 1 --quality ultra
python explorer.py --count 20 --quality low
```

## 開発
- [要求仕様](docs/REQUIREMENTS.md)
- [設計・移行方針](docs/ARCHITECTURE.md)
- [ロードマップ](ROADMAP.md)
- [開発ルール](AGENTS.md)

Pythonコードはsrc/、汎用初期設定はdefaults/、個人設定・画像・評価・ログ・実ワークフローはlocal/。モデルはComfyUI側。更新はgit pull。v0.4.5は配布済みv0.4.4を移植したもの。Linuxでの単体テスト5件、Tkinter仮想ディスプレイでの画質選択とDry-runを確認。Windows/GPUは未検証。
