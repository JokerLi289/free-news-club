# Free News Club 管理后台（Worker）
独立 Cloudflare Workers Free 服务，原 GitHub Pages 不迁移、不改变公开权限。
管理员只允许经过 GitHub App OAuth 验证的仓库所有者（固定 GitHub 用户 ID、仓库 ID）。GitHub App 仅安装于 Free News Club，授权 Actions 读写、Contents 只读和 Metadata 只读。禁止使用全账号 PAT 或在静态页面保存秘密。首次登录走 OAuth + PKCE；7 小时以内使用加密 HttpOnly 安全 Cookie，无需访问 GitHub 控制台。过期后重新登录。所有操作核对仓库权限，POST 检查同源及 CSRF。当前支持快照、信源健康、本期新闻查看、最近运行及版本、手动触发既有工作流；RSS 与稿件编辑不开放。

部署需要在用户的 Cloudflare Worker 中配置 GITHUB_CLIENT_ID 变量和 GITHUB_CLIENT_SECRET 加密 Secret，不提交任何值。GitHub App 的 callback URL 是 Worker 正式地址 /callback。禁用 Worker 预览或固定正式 origin（代码已固定），避免其他部署 URL 被误用。只安装到本仓库，回调成功后确认用户 ID、仓库 ID 和 push 权限。
在正式启用前检查匿名首页显示登录入口、匿名 POST 拒绝、非所有者拒绝、真实所有者可登录、可查看信源及运行记录，手动更新仅在明确点击后执行。
测试: node --test worker.test.mjs。测试中的虚拟密钥及 token 不能用于真实账户。
