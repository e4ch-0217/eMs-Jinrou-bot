"""時間の設定(秒)。数字を変えたいときは、ここだけ直します。"""

HOPE_SECONDS = 30            # 希望役職の受付
FIRST_NIGHT_SECONDS = 10     # 初日の夜(襲撃なし)
NIGHT_SECONDS = 60           # 夜の行動(人狼の相談もこの間)
RESULT_DELAY = 5             # 夜の結果が出てから夜明けまで
MORNING_SECONDS = 5          # 朝の犠牲者の説明(遺言がないときの間)
VICTIM_WILL_SECONDS = 10     # 襲撃された人の遺言(進行に関係ないことのみ)
REACTION_SECONDS = 3            # 処刑のあとの遺言リアクション(全員が話せる。笑い声など)
EXECUTED_WILL_SECONDS = 30   # 処刑された人の遺言(「意見終了」で早く終えられる)

DISCUSSION_PER_PLAYER = 40   # 議論: 残り1人あたり。30秒単位に切り上げる
EXTEND_SECONDS = 60          # 延長1回の長さ
EXTEND_MAX = 4               # 延長は1試合4回まで(時短は無制限)

NOTE_VOTE_SECONDS = 60       # ワンナイト人狼の投票の時間
WORDWOLF_VOTE_SECONDS = 60   # ワードウルフの投票の時間
VOTE_GRACE_SECONDS = 10      # 「投票が始まります」の猶予(ここで1番手に割り込める)
VOTE_CONFIRM_SECONDS = 25    # 自分の番で、投票先を確定するまでの時間
VOTE_SPEECH_SECONDS = 40     # 投票のスピーチ
TIE_SPEECH_SECONDS = 20      # 決選投票に残った人の主張
TIE_VOTE_SECONDS = 30        # 決選投票の時間

# 突然死: VCから抜けたまま次の朝の発表までに戻らなければ突然死(夜が1回だけのゲームは、その場で)
CLEANUP_SECONDS = 180        # 終了後、天国などを削除するまで
