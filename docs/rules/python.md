# Python開発ルール

## パッケージ管理
- uvのみを使用し、pipは使用しない
- インストール: `uv add package`
- ツール実行: `uv run tool`
- アップグレード: `uv add --dev package --upgrade-package package`
- 禁止: `uv pip install`、`@latest`構文
- pyproject.toml更新時は必須: `uv pip compile pyproject.toml > requirements.txt`

## コード品質
- すべてのコードにタイプヒントが必要
- パブリックAPIにはdocstringが必要
- 関数は集中的で小さくする
- 既存のパターンに正確に従う
- 行の長さ: 最大120文字
- import文は必ずファイルの先頭（モジュールレベル）で定義する。関数内でのimportは禁止

## テスト要件
- フレームワーク: `uv run --frozen pytest`
- 非同期テスト: asyncioではなくanyioを使用
- カバレッジ: エッジケースとエラーをテスト
- 新機能にはテストが必要
- バグ修正にはリグレッションテストが必要
- 新しい機能や既存の機能を変更する場合は、必ずテストを実装する
- 新しいファイルやメソッドを作成する場合は、対応するテストを同時に実装する

## Pythonツール

### コードフォーマット

#### Ruff
- フォーマット: `uv run --frozen ruff format .`
- チェック: `uv run --frozen ruff check .`
- 修正: `uv run --frozen ruff check . --fix`
- 重要な問題:
  - 行の長さ（120文字）
  - インポートソート（I001）
  - 未使用のインポート
- 行の折り返し:
  - 文字列: 括弧を使用
  - 関数呼び出し: 適切なインデントで複数行
  - インポート: 複数行に分割

#### 型チェック
- ツール: `uv run --frozen ty`
- 要件:
  - Optionalの明示的なNoneチェック
  - 文字列の型絞り込み
  - チェックが通る場合、バージョン警告は無視可能

#### Pre-commit
- 設定: `.pre-commit-config.yaml`
- 実行: git commitで実行
- ツール: Prettier（YAML/JSON）、Ruff（Python）
- Ruffアップデート:
  - PyPIバージョンをチェック
  - 設定revを更新
  - 設定を最初にコミット

## エラー解決

### CI失敗
- 修正順序:
  1. フォーマット
  2. 型エラー
  3. リンティング
- 型エラー:
  - 完全な行コンテキストを取得
  - Optional型をチェック
  - 型絞り込みを追加
  - 関数シグネチャを確認

### 一般的な問題
- 行の長さ:
  - 括弧で文字列を分割
  - 複数行の関数呼び出し
  - インポートを分割
- 型:
  - Noneチェックを追加
  - 文字列型を絞り込む
  - 既存のパターンに合わせる
