# MCP サーバー（読み取り専用）

AIクライアント（Muse等）から、事業所スコープ付きの読み取り専用ツールを利用できます。

- URL: `https://taminoie.com/mcp/`
- 方式: MCP Streamable HTTP（JSON-RPC 2.0、POSTのみ）
- 認証: `Authorization: Bearer <token>`
- トークンは EC2 の `.env` の `MCP_API_TOKENS` に JSON（token -> office_id）で保存します。実トークンをリポジトリやチャットに書かないでください。
- 事業所を追加する場合は、強いランダムトークンを生成し、`MCP_API_TOKENS` のJSONに `"<token>": <office_id>` を追加して web を再起動します。

クライアント設定例:

```json
{
  "mcpServers": {
    "taminoie": {
      "url": "https://taminoie.com/mcp/",
      "headers": { "Authorization": "Bearer <token>" }
    }
  }
}
```

ツール（すべて読み取り専用）: `list_users`, `get_monthly_record`, `list_diary_entries`, `list_unsubmitted_reports`, `get_calendar_day`
