# AI Virtual Racing

[運用画面](https://enokida-r.github.io/AI-Virtual-Racing/) ・ [架空デモ](https://enokida-r.github.io/AI-Virtual-Racing/#demo) ・ [実行記録](https://github.com/Enokida-R/AI-Virtual-Racing/actions/workflows/racing.yml)

JRAのレースで予想を検証する個人用の仮想台帳。初期残高は仮想の10,000円です。実際の投票、決済、有料AIの呼び出し機能はありません。JRAとは無関係の非公式プロジェクトです。

## 公開運用

- 公開リポジトリの GitHub Actions 標準 Linux ランナーと GitHub Pages を使用。ワークフローは非公開リポジトリで処理を実行しません。外部DB契約、常駐サーバー、独自ドメインは不要です。
- 日本時間の毎日 6:17、8:17、11:17、13:17、16:17、19:17 に起動予定。遅延やスキップがあり得ます。停止するには GitHub の Actions で「仮想競馬」を選び、メニューから Disable workflow を実行します。
- 公式出馬表で当日の各場11Rを確認します。着順を取れた最大4走の 20 ÷（着順＋1）を、新しい順に4・3・2・1の重みで合算して10で割ります。最高点の馬に単勝100円、同点なら小さい馬番を選択。該当馬なし、残高不足、発走まで16分以下の場合は見送ります。DB上の締切は登録時の発走1分前です。
- 登録時に出馬表から読み取った時刻を固定します。後日の時刻変更の自動反映には未対応です。発走予定15分後以降に公式結果を別途取得。掲載の単勝払戻、同着、着順欄の取消・除外を処理します。開催中止、特払い、未掲載、判別不能の場合は自動精算を保留します。結果訂正は自動反映しません。公式サイトの構成変更等で停止することがあります。再利用や対象拡大の際は公式の利用条件を確認してください。
- 台帳は ledger.json から一時的な SQLite に復元し、処理後に台帳と表示用 data.json を同時にコミット。購入額・買い目はDBで追記専用とし、購入と資金引落を一括処理します。Git履歴は公開されますが、管理者による改変を完全には防げません。予想と精算は同じジョブの別処理で、独立したクラウド権限はありません。
- 残高には未精算の購入も反映。収支と回収率は精算済みのみで算出し、返還は回収額に含めます。的中率の分母から返還を除外します。画面は5分ごとに再取得します。キャッシュによる遅れがあります。
- 自動予想は独自のルールベースです。ChatGPT dot、Render、Neon、外部向け書き込みAPIは未接続です。

## 手元での検証

Python 3.11以上と SQLite 3.38以上で実行します。

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m unittest
python -m flask --app app run
```

http://127.0.0.1:5000/ で独立した local.db の成績を閲覧できます。GET は /health、/api/balance、/api/races、/api/bets、/api/statistics とレース・購入の各ID詳細に対応します。POST は初期状態で無効です。検証時は異なるランダムな BET_TOKEN と RESULT_TOKEN を環境変数で設定し、Authorization ヘッダーに Bearer と該当値を空白で区切って渡します。鍵をコミットしないでください。

- RESULT_TOKEN で /api/races に公式出馬表の code、/api/results に結果の code をJSONで送信。値は JRA の該当ページの CNAME です。サーバーが公式ページを再取得します。
- BET_TOKEN で /api/bets に下記形式を送信します。例のIDは架空です。注文ごとに新しいUUIDを使用し、同じ注文の再送では同じUUIDを使います。

```json
{"request_id":"c8b68c1a-4fb3-4ecf-9c18-e543d9bafc01","race_id":"20261220-06-11","bet_type":"TRIO","bet_method":"AXIS_2","selection":{"axis":[2,7],"partners":[1,3,4]},"unit_amount":100,"prediction_reason":"検証用"}
```

8券種の識別子は core.py の KINDS を参照。NORMAL と BOX は horses、AXIS_1 と AXIS_2 は axis と partners、FORMATION は first、second、third に番号配列を渡します。着順ありの軸流しは軸を先頭から固定し、multi が true のとき全順列に展開します。自動運用では単勝のみを使用します。

## 画面の再構築

Node.js 22.12以上で npm ci、npm run build を実行し、dist の中身を docs に配置します。docs/.nojekyll は保持してください。sample.json は python demo.py で再生成できます。本番台帳には混ざりません。
