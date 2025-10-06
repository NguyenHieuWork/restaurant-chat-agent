#!/bin/bash

# 標準入力からJSONを読み取る
INPUT=$(cat)
CWD=$(pwd)

# 開発中ではない場合は終了
if [ ! -e "$CWD/.add-feature-now" ]; then
    exit 0
fi

TRANSCRIPT_PATH=$(echo "$INPUT" | jq -r '.transcript_path')

if [ -f "$TRANSCRIPT_PATH" ]; then
  CWD=$(cat "$TRANSCRIPT_PATH" | jq -r '.cwd')
  
  # 最後のアシスタントメッセージを一時変数に格納
  LAST_MESSAGES=$(cat "$TRANSCRIPT_PATH" | \
    jq -r 'select(.type == "assistant") | .message.content[]? | select(.type == "text") | .text' 2>/dev/null)
  if [ -n "$LAST_MESSAGES" ]; then 
    echo "$LAST_MESSAGES" | grep -q "[進捗状況]" && exit 0
  fi
fi

DEVELOPMENT_STATUS=$(cat << 'EOF'
次のような報告がメッセージに含まれていません。必ず完了した項目と進捗中の項目がわかるようにしてください。
---
[進捗状況]
0. `.add-feature-now` 作成 [完了]
1. 既存のコードをすべて読み込み、現在のコードを理解する <-- いまここ
2. 機能実装のための設計を立案する（`camel-ai-call-specialist`エージェント使用）
3. 結合テストシナリオを作成する
4. ユニットテストの検査項目を作成する
5. 検査項目を1つずつ実装する
6. 既存テストへの影響確認（必要に応じて`test-lint-type-fixer`/`bug-fix-specialist`エージェント使用）
7. コード品質チェック（必要に応じて`test-lint-type-fixer`エージェント使用）
8. テストコードと実装の確認
9. ユーザーに動作確認をお願いする
10. ドキュメント更新（必要に応じて`docs-updater`エージェント使用）
11. gitにコミットする
12. `.add-feature-now` 削除
EOF
)

ESCAPED_DEVELOPMENT_STATUS=$(echo "$DEVELOPMENT_STATUS" | jq -Rs .)
cat << EOF
{
  "decision": "block",
  "reason": $ESCAPED_DEVELOPMENT_STATUS
}
EOF
