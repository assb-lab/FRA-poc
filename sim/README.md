# SPICE 検証（ngspice）

```bash
uv run --with matplotlib python sim/run_sim.py --plots   # results.md と out/*.csv, out/*.png を再生成
python3 sim/run_sim.py                                     # matplotlib なし（CSV と results.md のみ）
```

- 必要: ngspice（確認版 ngspice-47、`brew install ngspice`）、Python 3.10+。
- `models.lib`: データシート値から作った線形マクロモデル（OPA810M、THS4541M、OPA695M（電流帰還型）、OPA192M）。
  第2極などデータシートに直接値がないものは **ASSUMED**（ファイル先頭に記載）。感度ケースとして OPA810 の第2極 1/2、THS4541 の GBW +30 % を同時に評価する。
- ループ利得は Middlebrook の電圧注入（帰還経路に 0 V 源を挿入し T = −V(out側)/V(入力側)）で求め、
  |T| = 1 の位相余裕（PM）と −180° の利得余裕（GM）を判定（合格基準 PM ≥ 45°、GM ≥ 6 dB）。
- 信号経路は回路定数を `scripts/design.py` と同じ値で記述（変更時は両方を直すこと）。
- Monte Carlo（E/I 整合）は乱数シード 20261210 固定、200 回。抵抗 0.1 %、コンデンサ ±1 % の一様分布。

結果は [results.md](results.md)。限界（非線形性・雑音・PCB 寄生・DC/DC と LDO のループ未評価）は
[../adr/0008-spice-macro-models.md](../adr/0008-spice-macro-models.md) と [../reports/open_issues.md](../reports/open_issues.md) を参照。
