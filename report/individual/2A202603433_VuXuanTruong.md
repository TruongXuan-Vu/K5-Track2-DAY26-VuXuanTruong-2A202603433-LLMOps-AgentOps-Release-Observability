# Báo cáo cá nhân · Day26 Release gate — VuXuanTruong-2A202603433

> Mọi nhận định dưới đây dẫn bằng chứng của chính lần chạy trong repo này: trace id, version/digest, metric trong `submission/reports/`, dòng trong `release/audit_log.jsonl`.

## 1. Thông tin

- Họ tên: Vũ Xuân Trường
- MSSV (trùng `student.yaml`): 2A202603433
- Email: 26ai.truongvx@vinuni.edu.vn
- Link repository: https://github.com/TruongXuan-Vu/K5-Track2-DAY26-VuXuanTruong-2A202603433-LLMOps-AgentOps-Release-Observability
- Dataset version (in ra khi chạy `eval`): `ds-bbecf6971b` (main), `ds-89b5847a89` (peak)
- Hệ điều hành / Python: Windows 11 (win32 10.0.26300) / Python 3.12.10

## 2. CP1 — Trace agent ADK

- **Example 1** (span tool): agent `hello_agent` gọi tool `say_hello`, in ra `Hello Langfuse 👋`. Trace id: **`ab08ea37bcfe9756a00dd344cee10bf5`**. Ảnh: `submission/evidence/cp1-trace-example1.png`.
- **Example 2** (`hello-agent-request`): trace id **`acb39b4063dab86c28850879be8dc570`**, có tags `google-adk`, `cookbook` và metadata `example=named-trace`. Ảnh: `submission/evidence/cp1-trace-named.png`.
- **Example 3** (`research-pipeline`): trace id **`fbdf179cc5992d203f5547cb8f49525d`**, 2 span riêng `researcher` và `writer`, mỗi span có token usage; `writer` tóm tắt đúng nội dung `researcher` trả về (đọc qua session state `research_notes`). Ảnh: `submission/evidence/cp1-trace-pipeline.png`.
- **Example 4** (score): trace `adk-request` mang score `user-feedback = 1` (NUMERIC, comment "The answer was helpful."). Trace id: **`a2170494cc59dd80be27c37c31df48b6`**. Ảnh: `submission/evidence/cp1-trace-score.png`.
- **Vì sao Example 2 phải dùng `run_async()`:** `propagate_attributes(...)` gắn tên/tag/metadata vào **OTel context của task hiện tại**. `runner.run()` là generator đồng bộ, nó chặn thread và ADK chạy phần async bên trong một event loop/context khác, nên context do `propagate_attributes` đặt không được kế thừa xuống các span con — trace sinh ra mất tên/tag/metadata. `runner.run_async()` được `await` ngay trong cùng context, nên các span ADK tạo ra là con của context đó và nhận đủ attributes. Bằng chứng quan sát được: trace Example 1 (dùng `run()`) không có tag/metadata, còn `hello-agent-request` (dùng `run_async()`) hiện đủ `google-adk`, `cookbook`, `example=named-trace`.

## 3. CP2 — Release unit và baseline

- **Digest của v1:** `sha256:417e8368e80dc27a` (registry: `release/registry.json`, version 1, nhãn `production`).
- **Trường nằm trong digest:** `model`, `params`, `prompt`, `tools` (`PINNED_FIELDS` trong `src/lab/bundle.py:15`). **Không** nằm trong digest: `name`, `description`, `commit_message` — đây là metadata mô tả cho người đọc, không đổi hành vi của trợ lý, nên đổi chúng không được tạo version mới. Bằng chứng: `scratch/v1-temp.yaml` chỉ đổi `temperature 0.2 → 0.9` đã cho digest khác hẳn `sha256:a20cae0b039ee835`, trong khi test `test_digest_ignores_description` xác nhận thêm `description` không đổi digest.
- **Metric baseline v1** (`submission/reports/eval-v1-417e8368.json`):

  | Metric | v1 |
  |---|---|
  | score | 70.0% |
  | category / priority / escalate | 95.0% / 60.0% / 55.0% |
  | json_valid | 95.0% |
  | tool_error | 0.0% |
  | p95 latency | 1074 ms |
  | cost / item | $0.000065 |

- **Field yếu nhất:** `escalate` (55%), kế đó `priority` (60%). Cả 3 lỗi escalate tìm thấy đều cùng một kiểu: gold `false` nhưng v1 trả `true` (báo động thừa), vì prompt v1 không có luật escalate nào.
  - `T001` — trace **`00c451a36b816b2f1845b93f9d2bbaab`**: gold `escalate=false`, output `"escalate": true` (đơn giao trễ 2 ngày).
  - `T010` — trace **`834407e76f45b323fccefedb3d1212bd`**: gold `escalate=false`, output `"escalate": true` (đơn quá hạn 2 ngày).
  - (thêm) `T016` — trace `d8f1766d10622a3c3662e9b60f61a036`: gold `false`, output `true`.
- **Sửa `v1.yaml` sau khi đăng ký thì sao:** `src/run.py:45-48` và `src/lab/release.py:84-87` so digest file với digest trong registry; lệch là dừng ngay với thông báo *"File ... đã bị sửa sau khi đăng ký: digest ... khác ... Version là bất biến"*. Như vậy là đúng vì version phải bất biến — nếu cho sửa file thì "v1" không còn là thứ đã chạy và rollback sẽ khôi phục sai. Muốn đổi phải tạo bundle mới (v2).

## 4. CP3 — Eval gate

- **Lần INCONCLUSIVE** (`submission/evidence/cp3-gate-inconclusive.txt`):
  ```
  python src/run.py gate --baseline submission/reports/eval-v1-417e8368.json \
                         --candidate submission/reports/eval-v1-limit10.json
  GATE (gate-v1): INCONCLUSIVE
    - candidate: n=10 < min_samples=15
  [exit code = 2]
  ```
  Candidate chỉ chạy 10 ticket nên chưa đủ mẫu; gate **không** kết luận chất lượng mà kết luận "chưa đủ bằng chứng".
- **Lần với bundle `scratch/`** (`submission/evidence/cp3-gate-scratch.txt`): `scratch/v1-temp.yaml` (temperature 0.9) so với baseline → **FAIL**, chỉ hỏng 1 check:
  ```
  [OK ] json_valid_rate   0.9500 >= 0.95
  [OK ] tool_error_rate   0.0000 <= 0.05
  [X  ] score_drop        0.0667 <= 0.02
  [OK ] p95_latency_ratio 1.0000 <= 1.3
  [OK ] cost_ratio        1.0000 <= 2.0
  ```
  Score 70.0% → 63.3%. Đáng chú ý: bundle này vẫn đạt **mọi ngưỡng tuyệt đối**, chỉ có `score_drop` bắt được.
- **INCONCLUSIVE khác FAIL thế nào:** FAIL nghĩa là "đã có đủ bằng chứng và bằng chứng nói không đạt"; INCONCLUSIVE nghĩa là "bằng chứng chưa đủ để kết luận". Cả hai đều **không phải PASS** và đều chặn merge (`exit 1`/`exit 2`, workflow `eval-gate.yml:47-48`). Coi INCONCLUSIVE là PASS sẽ cho phép phát hành một bản mà ta chưa đo được gì.
- **Vì sao `score_drop` so với baseline:** ngưỡng tuyệt đối không biết bản đang chạy tốt đến đâu. v2 có score 88.3%; một candidate 80% vẫn "cao" nếu chỉ so ngưỡng 60%, nhưng thực tế đã tụt 8.3 điểm so với production — đó mới là regression cần chặn. Ngược lại, nếu baseline vốn yếu thì ngưỡng tuyệt đối sẽ chặn oan mọi candidate. So với baseline đo đúng *mức tụt*, không đo *mức tuyệt đối*.

## 5. CP4 — Candidate và phát hành

- **Sửa gì trong `v2.yaml`:** thêm vào prompt (a) luật priority `P1/P2/P3` rõ ràng, (b) luật `escalate: true khi ...`, (c) một ví dụ. Nhắm đúng 2 field yếu ở CP2 là `priority` (60%) và `escalate` (55%). Giữ nguyên `model: logix-mini`, `temperature: 0.2`, `max_tokens: 256`, tool schema `lookup_order(order_id)`.
- **Metric v1 → v2** (`eval-v1-417e8368.json` vs `rel-3f27d28395-candidate.json`):

  | Metric | v1 | v2 |
  |---|---|---|
  | score | 70.0% | **88.3%** |
  | category / priority / escalate | 95.0% / 60.0% / 55.0% | 95.0% / **85.0%** / **85.0%** |
  | json_valid | 95.0% | 95.0% |
  | tool_error | 0.0% | 0.0% |
  | p95 latency | 1074 ms | 1124 ms |
  | cost / item | $0.000065 | $0.000084 |

- **Đánh đổi cost/latency:** p95 ratio = 1124/1074 = **1.0466** (giới hạn 1.3 → còn dư); cost ratio = 0.000084/0.000065 = **1.2923** (giới hạn 2.0 → còn dư). Cái giá là prompt dài hơn nên tốn input token hơn ~29%, nhưng đổi lại +18.3 điểm score.
- **Release `paused` rồi `promoted`:**
  - `rel-2313632f72` — `INCONCLUSIVE` → `paused` (judge_coverage 55% < 90% ở cả baseline và candidate). Evidence: `submission/reports/rel-2313632f72-*.json`.
  - `rel-3f27d28395` — `PASS` → `promoted`. Evidence: `submission/reports/rel-3f27d28395-*.json`.
- **Link PR có check `eval-gate` xanh:** https://github.com/TruongXuan-Vu/K5-Track2-DAY26-VuXuanTruong-2A202603433-LLMOps-AgentOps-Release-Observability/pull/3 (đã merge)
- **So sánh trace v1 và v2 trên cùng ticket `T001`:**
  - v1: trace **`00c451a36b816b2f1845b93f9d2bbaab`** → `"escalate": true` (sai, gold `false`).
  - v2: trace **`b3a13e1a570b6c7dfd112e8090c97b1f`** → escalate đúng.
  - Ảnh: `submission/evidence/cp4-trace-v1-vs-v2.png`.

## 6. CP5 — Báo cáo sự cố hotfix

- **Timeline** (giờ UTC, lấy từ `release/audit_log.jsonl`):

  | Giờ | Sự kiện | Release id |
  |---|---|---|
  | 09:35:45 | Hotfix v3 bị gate chặn (`FAIL`, score_drop 13.33%) | `rel-cfcbec50da` |
  | 09:35:53 | Sales ép override, promote khẩn cấp v3 | `rel-34c12f3267` |
  | 09:36:04 | Rollback production về v2 | `rel-e2fe238847` |

- **Thay đổi trong hotfix** (`diff --a v2 --b v3-hotfix`): chỉ khác trường `params`:
  ```
  - {"temperature": 0.2, "max_tokens": 256}
  + {"temperature": 1.0, "max_tokens": 256}
  ```
  Commit message của đồng nghiệp: *"Câu trả lời tự nhiên, bớt máy móc cho đội CSKH"* — nghe hợp lý, và không đổi model/tool nên rất dễ lọt review bằng mắt.
- **Nguyên nhân gốc** và chuỗi bằng chứng:
  1. `temperature 0.2 → 1.0` làm tăng độ nhiễu khi chọn nhãn, khiến các field khó (`priority`, `escalate`) sai nhiều hơn.
  2. Biểu hiện trong trace (≥ 2 trace id):
     - `T003` — trace **`b60b0dfdc2687294f9b4b7f473cf6ff2`**: gold `priority=P1`, output `P3`.
     - `T007` — trace **`5fb8ebbd0d0524d80ce651f78f64b279`**: gold `priority=P1`, output `P2`.
     - `T010` — trace **`b74108dc4bd70041813b73957fa776ac`**: gold `escalate=false`, output `true`.
  3. Check gate hỏng: `score_drop = 0.1333 > 0.02` (score 88.3% → 75.0%); 4 check còn lại đều đạt.
- **Nếu policy chỉ có ngưỡng tuyệt đối, lỗi này có bị bắt không?** **Không.** Cả 2 ngưỡng tuyệt đối đều đạt: `json_valid_rate = 0.95 >= 0.95` và `tool_error_rate = 0.0 <= 0.05`. Tỉ lệ thuận cũng đạt (`p95 ratio = 1.0`, `cost ratio = 1.0`). Chỉ có `score_drop` (so với baseline v2 88.3%) mới bắt được mức tụt 13.3 điểm. Đây chính là lý do policy cần nhánh `relative`.
- **Override:** `name=emergency-promotion-v1`, `reason="Sales yeu cau len gap trong toi nay; quan ly van hanh dong y chiu rui ro, theo doi sat 2 gio"`, `ticket=INC-2612-001`. Override nên được kiểm soát bằng: danh sách tên override đóng trong policy, bắt buộc reason + ticket, ghi audit append-only, và tự động tạo cảnh báo/expiry để buộc review lại trong N giờ.
- **Rollback:** `python src/run.py rollback --to-version 2 --reason "..." --ticket INC-2612-001`, thực hiện 09:35:53 → 09:36:04, tức **~11 giây**. Nhanh hơn rollback code vì chỉ dời nhãn `production` trong registry sang digest v2 đã có sẵn — không build, không deploy, không chạy lại eval; artifact của v2 vẫn nguyên vẹn vì version là bất biến.
- **Phòng ngừa:** (1) thêm check `relative` cho từng field (`priority_acc`, `escalate_acc`) chứ không chỉ `score` tổng; (2) chặn thay đổi `params` ngoài khoảng cho phép (ví dụ `temperature <= 0.3`) bằng policy; (3) bắt buộc PR kèm report gate trước khi review; (4) override phải có người thứ hai duyệt và tự hết hạn.
- **Link PR có check `eval-gate` đỏ:** https://github.com/TruongXuan-Vu/K5-Track2-DAY26-VuXuanTruong-2A202603433-LLMOps-AgentOps-Release-Observability/pull/4 (đã đóng, không merge)

## 7. Bonus

### B1 — Canary sticky (`src/lab/canary.py`, `tests/test_my_canary.py`)

- Test tôi viết kiểm tra 3 điều: (a) session đã gán ở 0% **vẫn ở stable** khi tăng lên 100% — nếu `assign` bốc thăm lại mỗi lượt thì test này fail; (b) gọi lặp 20 lần trong cùng session luôn trả cùng cohort; (c) `abort` trả danh sách canary đã sort, đưa tỉ lệ về 0, session mới đi stable còn session đang mở giữ cohort cũ để drain.
- **Vì sao hash ổn định theo `session_id` vẫn chưa đủ:** hash chỉ đảm bảo cùng một session ra cùng một bucket, nhưng nếu mỗi lượt vẫn so `bucket < canary_percent` với tỉ lệ *hiện tại* thì khi tỉ lệ tăng 5% → 25% → 50%, một ticket đang mở có bucket 30 sẽ nhảy từ stable sang canary giữa cuộc hội thoại. Phải **lưu assignment một lần** cho session đó, không đánh giá lại.

### B2 — Drift (`src/lab/drift.py`, log `submission/evidence/b2-drift.txt`)

- **PSI = 1.3412 → `drift`**. Phân phối thay đổi mạnh: `giao_tre` 40.0% → 57.5%, `hang_hong` 35.0% → 5.0%, `khac` 0% → 10.0%.
- **Metric production trên dữ liệu cao điểm** (`submission/reports/eval-v2-5d330810.json`, bundle v2 **không đổi**): score 88.3% → **81.7%**, `category` 95.0% → **75.0%**, `json_valid` 95.0% → **90.0%** (dưới ngưỡng tuyệt đối 95%). Vậy drift làm metric production tụt dù bundle y nguyên — nếu chỉ nhìn metric sẽ tưởng là regression của code.
- **Ngưỡng cảnh báo đề xuất:** PSI < 0.1 ổn định, 0.1–0.2 watch, > 0.2 drift (đúng quy ước trong `drift.py:31`). Để tránh báo động giả, nên tính PSI trên cửa sổ trượt 7 ngày, chỉ alert khi vượt 0.2 **hai cửa sổ liên tiếp**, và tách cảnh báo drift khỏi cảnh báo chất lượng — drift chỉ là "đầu vào đổi", còn tụt score mới là "hành vi xấu đi".

## 8. Khó khăn và cách xử lý

- **Gemini `503 UNAVAILABLE`** khi chạy CP1 với `gemini-3.5-flash`: *"This model is currently experiencing high demand"*. Xử lý theo gợi ý trong `.env.example`: đổi `GEMINI_MODEL` sang `gemini-3.5-flash-lite`, chạy lại thành công cả 4 example. Đây là lỗi phía dịch vụ, không phải code.
- **Langfuse Cloud đã bỏ endpoint trace v3** (410, "Removed on 2026-11-16"): khi kiểm tra trace id bằng `lf.api.trace.get()` thì lỗi; phải dùng `GET /api/public/v2/observations` để đối chiếu. Bản thân SDK ghi trace (`start_as_current_observation`) vẫn hoạt động bình thường — đã xác nhận trace id khớp bằng một probe.
- **`pip install` xung đột phiên bản OpenTelemetry**: `google-adk` kéo `opentelemetry-sdk 1.45.2` trong khi `langfuse` muốn 1.46.1. Kiểm tra lại thì cả `langfuse`, `google.adk` và instrumentor đều import và chạy được, nên giữ nguyên.
- **`eval` ghi đè report baseline**: `cmd_eval` đặt tên file theo `{stem}-{digest}`, nên chạy `--limit 10` sẽ ghi đè report baseline đầy đủ. Phải dùng `--out` để giữ cả hai bản.

## 9. Tự đánh giá

- **C1 (10):** 9/10 — 4 trace đúng yêu cầu, giải thích `run_async` có dẫn chứng; trừ 1 vì ảnh chụp cần bổ sung.
- **C2 (15):** 14/15 — digest và test đạt, report tái lập được, xác định đúng field yếu kèm 3 trace.
- **C3 (25):** 24/25 — gate đủ 5 check, cả 2 nhánh INCONCLUSIVE và FAIL đều có log.
- **C4 (20):** 18/20 — v2 PASS, số liệu trước/sau rõ, audit đủ `paused` + `promoted`; còn thiếu ảnh PR xanh.
- **C5 (20):** 18/20 — chặn đúng, nguyên nhân gốc có diff + 3 trace, override và rollback đúng quy trình; còn thiếu ảnh PR đỏ.
- **C6 (10):** 10/10 — đúng tên repo/file, đủ artifact, link PR và email đã có.
- **Bonus B1 + B2:** 9/10.
- **Điều học được nhiều nhất:** một thay đổi "vô hại" như `temperature 0.2 → 1.0` vẫn giữ JSON hợp lệ và tool không lỗi, nên mọi ngưỡng tuyệt đối đều cho qua; chỉ có so với baseline mới thấy mất 13.3 điểm. Và version bất biến + rollback bằng dời nhãn là thứ biến rollback từ "deploy lại" thành "13 giây".

## 10. Tài liệu tham khảo

- Slide Day26 (§1–§5), `README.md`, `CHECKPOINTS.md`, `RUBRIC.md`, `RULES.md` của lab.
- Langfuse Cookbook "Observability for Google ADK": https://colab.research.google.com/github/langfuse/langfuse-docs/blob/main/cookbook/integration_google_adk.ipynb
- Langfuse docs — Observations API v2 (`/api/public/v2/observations`).
- Google ADK Python docs — `Agent`, `Runner`, `Workflow`, `output_key`.
- **Công cụ AI đã dùng:** dùng trợ lý AI (ZCode) để: soát cấu trúc repo và liệt kê TODO; gợi ý cách cài `compute_digest`/`decide`/`decide_and_record`/`assign`/`abort`/`psi`; debug lỗi `503` của Gemini và xung đột phiên bản OpenTelemetry; soạn nháp báo cáo từ số liệu thật trong `submission/reports/`. Toàn bộ số liệu, trace id và quyết định thiết kế `v2.yaml` được kiểm chứng bằng lần chạy thực tế trong repo này.
