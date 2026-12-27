# my-termux

Termux のホームディレクトリとパッケージを Ansible で管理するためのリポジトリです。OpenKeychain の SSH 鍵を Termux の `ssh` から使う [OkcAgent](https://github.com/nananek/OkcAgent) の `okc-agents`（`okc-ssh-agent` / `okc-gpg`）の導入と自動起動も設定します。

## 構成

| ファイル | 役割 |
| --- | --- |
| `bootstrap.sh` | まっさらな Termux に Python と Ansible を入れ、`site.yml` を実行する |
| `site.yml` | パッケージ、okc-agents の導入、`~/.bashrc`、`~/.gitconfig`、`~/.ssh/config`、`~/.termux/termux.properties` を管理する |
| `group_vars/all.yml` | パッケージ一覧、Git の名前とメール、SSH 設定などの既定値 |
| `group_vars/termux.yml.sample` | 端末ごとの上書き設定の見本。`termux.yml` にコピーして使う（`termux.yml` は git 管理外） |
| `inventory/hosts.yml` | 端末自身（localhost）を `termux` グループに入れる |

## 使い方

前提:

- Termux に [OpenKeychain](https://github.com/open-keychain/open-keychain) と OkcAgent アプリ 0.4.0 以降（[F-Droid リポジトリ](https://nananek.github.io/OkcAgent/repo) または [GitHub Releases](https://github.com/nananek/OkcAgent/releases)）を入れておく。Termux の `okc-agents` パッケージは不要（入っていれば playbook が外す）
- このリポジトリを `~/my-termux` に clone しておく

```bash
cd ~/my-termux
bash bootstrap.sh
```

`bootstrap.sh` は次の順に動きます。

1. `pkg update`
2. `bash-completion`、`python`、`python-cryptography`、`git`、`openssh`、`procps`、`termux-tools`、`vim` を導入
3. `~/.local/share/ansible-venv` に venv を作り、`ansible-core` を固定版（2.22.1）で導入
4. `site.yml` を実行

2 回目以降は `~/.local/share/ansible-venv/bin/ansible-playbook site.yml` だけで適用できます。`bootstrap.sh` に渡した引数はそのまま `ansible-playbook` に渡ります（例: `bash bootstrap.sh --tags shell`）。実行ログはリポジトリ内の `ansible.log` に残ります（git 管理外）。

初回の `pkg update` でミラー選択が出たら、既定のままで構いません。

## 端末ごとの設定

ホスト名やユーザー名など、リポジトリに残したくない設定は `group_vars/termux.yml` に書きます。このファイルは `.gitignore` 済みです。

```bash
cp group_vars/termux.yml.sample group_vars/termux.yml
```

`group_vars/termux.yml` の値は `group_vars/all.yml` の同名変数を置き換えます。たとえば次の 2 つを書けます。

- `termux_ssh_user`: `~/.ssh/config` の `Host *` に `User` として書く既定ユーザー（Termux のユーザー名はデスクトップと違うため）
- `termux_ssh_hosts`: 個別ホストの `HostName`・`User`・`Port` を追記する

既定値の一覧は `group_vars/all.yml` を参照してください。

- `termux_packages`: 入れておくパッケージ
- `termux_git_user_name` / `termux_git_user_email`: `~/.gitconfig` の値
- `termux_ssh_user`: `Host *` の `User`
- `termux_ssh_hosts`: `~/.ssh/config` に追記する `Host` の一覧（`name` / `hostname` / `user` / `port` / 任意で `proxyjump`）
- `termux_authorized_keys`: 空でなければ `~/.ssh/authorized_keys` をこの内容で上書き
- `termux_known_hosts`: `~/.ssh/known_hosts` に冪等に登録するホスト鍵の一覧（`name` と `key`）
- `termux_termux_properties`: `~/.termux/termux.properties` の中身（OkcAgent アプリの「Run in Termux」を使うには `allow-external-apps = true` が必要）
- `termux_okc_agents_version` / `termux_okc_agents_base_url`: 取得する okc-agents のバージョンと配布元
- `termux_okc_agent_token`: 空でなければ `~/.config/okcagent/token` をこの値で書く

## 補完

`bash-completion` を入れるので、`ssh`・`scp`・`git` などの補完が効きます。`~/.bashrc` に `$PREFIX/share/bash-completion/bash_completion` を読むブロックも入ります。

## okc-agents の導入

Termux の `pkg install okc-agents` は 0.1.2 で共有トークンに対応していないため、`site.yml` は [OkcAgent](https://github.com/nananek/OkcAgent) の GitHub Pages から `okc-agents-<version>-<arch>.tar.gz` を取得し、`okc-ssh-agent` と `okc-gpg` を `$PREFIX/bin` に展開します。アーキテクチャは `uname -m` が `aarch64` か `x86_64` であることを確認します。

- 取得元: `termux_okc_agents_base_url`（既定 `https://nananek.github.io/OkcAgent/pkg`）
- バージョン: `termux_okc_agents_version`（既定 `0.2.2`）
- 旧 `okc-agents` パッケージが入っていれば先にアンインストールします
- ダウンロードした tarball の SHA-256 を `~/.local/state/my-termux/` に記録し、SHA-256 が変わったか、`$PREFIX/bin` に実行ファイルが無いときだけ展開します

共有トークンは `~/.config/okcagent/token`（0600）に置きます。OkcAgent アプリの「Set up Termux」で書き込むか、`group_vars/termux.yml` に `termux_okc_agent_token` を書いてください（空なら既存のファイルを触りません）。

OkcAgent アプリの「Set up Termux」は `~/.bashrc` に `# >>> OkcAgent: start okc-ssh-agent >>>` から始まる旧ブロックを追記します。my-termux の管理ブロックと二重になるため、`site.yml` がそのブロックを削除します。

## okc-ssh-agent の起動

`site.yml` は `~/.bashrc` に次の処理を入れます。

- `SSH_AUTH_SOCK` を `$PREFIX/tmp/okc-ssh-agent.sock` に固定する
- `okc-ssh-agent` が動いていなければ `okc-ssh-agent -a "$SSH_AUTH_SOCK"` で起動する

`okc-ssh-agent` は `OKC_AGENT_TOKEN` か `~/.config/okcagent/token` を読み、OkcAgent アプリとの通信に使います。

`~/.ssh/config` の `Host *` には同じソケットを指す `IdentityAgent` を書くので、対話シェル以外の `ssh` からも同じエージェントを使えます。`termux_ssh_identity_agent` を空にすれば `IdentityAgent` は出力しません。

## 注意

- `~/.bashrc` は既存の内容を残し、`# BEGIN my-termux ...` と `# END my-termux ...` の間だけを書き換えます
- `~/.termux/termux.properties` は丸ごと書き換えるので、追加の設定は `termux_termux_properties` に書いてください（OkcAgent アプリの「Run in Termux」を使うための `allow-external-apps = true` を含めています）
- Termux では `~` の展開が `/data` になり Ansible が一時ディレクトリを作れないため、`ansible_remote_tmp` を `$HOME/.ansible/tmp` に固定しています
- Android で動かないモジュール（`ansible.builtin.user` など）は使っていません
- OkcAgent アプリ側で SSH に使う鍵を選んでおいてください
