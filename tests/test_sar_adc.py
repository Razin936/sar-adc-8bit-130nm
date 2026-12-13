"""Part 2.5: cocotb tests. Python drives the SystemVerilog ADC (rtl/sar_adc_top.sv),
grades it with model/metrics.py and compares every code with the Python model.

Run from the project root:  python3 tests/test_sar_adc.py
"""
import os
import sys
from pathlib import Path

import numpy as np
import cocotb
from cocotb.clock import Clock
from cocotb.triggers import RisingEdge, FallingEdge, ClockCycles

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "model"))
from sar_adc import SarAdc                                     # noqa: E402
from metrics import sine_input, fft_metrics, dnl_inl           # noqa: E402

N, VREF = 8, 1.2
LSB = VREF / 2 ** N
CLK_PS = 83334                                                  # about 12 MHz (cocotb needs an even period)


async def run_adc(dut, vins):
    """Convert a list of input voltages back to back at 1 MS/s, return the codes."""
    cocotb.start_soon(Clock(dut.clk, CLK_PS, unit="ps").start())
    dut.rst_n.value = 0
    dut.start.value = 0
    dut.vin.value = float(vins[0])
    await ClockCycles(dut.clk, 2)
    dut.rst_n.value = 1
    dut.start.value = 1                                         # run continuously
    codes = []
    for k in range(len(vins)):
        await RisingEdge(dut.done)
        await FallingEdge(dut.clk)                              # code is stable now
        codes.append(int(dut.code.value))
        if k + 1 < len(vins):
            dut.vin.value = float(vins[k + 1])                  # next sample is still tracking
    dut.start.value = 0
    return np.array(codes)


def plot_sine(codes, expected, f, mismatches):
    """Save the RTL result as a picture: output codes vs the Python model, and the FFT."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(1, 2, figsize=(12, 4))
    n = 120
    ax[0].step(range(n), expected[:n], where="mid", lw=2.5, color="lightgray", label="Python model")
    ax[0].plot(range(n), codes[:n], ".", color="tab:blue", label="SystemVerilog RTL (cocotb)")
    ax[0].set(xlabel="Sample", ylabel="Output code",
              title=f"RTL vs Python model: {mismatches} of {len(codes)} codes differ")
    ax[0].set_ylim(-10, 310)
    ax[0].legend(loc="upper center", ncol=2, fontsize=8); ax[0].grid(alpha=0.3)
    nb = len(f["spectrum_dbc"])
    ax[1].plot(np.arange(nb) / len(codes), f["spectrum_dbc"], lw=0.8)
    ax[1].set(xlabel="Frequency (fraction of sample rate)", ylabel="Power (dBc)", ylim=(-130, 5),
              title=f"RTL FFT: SNDR {f['sndr']:.1f} dB, ENOB {f['enob']:.2f} bit")
    ax[1].grid(alpha=0.3)
    fig.tight_layout()
    out = ROOT / "docs" / "images"
    out.mkdir(parents=True, exist_ok=True)
    fig.savefig(out / "rtl_02_cocotb_vs_model.png", dpi=120)


def ramp_inputs(hits=16, overrange=8):
    k = np.arange(-overrange * hits, (2 ** N + overrange) * hits)
    return (k + 0.5) * LSB / hits


@cocotb.test()
async def test_sine_enob(dut):
    """Sine wave: ENOB from the RTL, and every code equal to the Python model."""
    model = SarAdc()
    vins = sine_input(model, 4096, 127)
    codes = await run_adc(dut, vins)
    expected = model.convert_array(vins)
    mismatches = int(np.sum(codes != expected))
    f = fft_metrics(codes, 127)
    dut._log.info(f"RTL: SNDR {f['sndr']:.2f} dB, SFDR {f['sfdr']:.2f} dB, ENOB {f['enob']:.2f} bit")
    dut._log.info(f"RTL vs Python model: {mismatches} of {len(codes)} codes differ")
    plot_sine(codes, expected, f, mismatches)
    assert mismatches == 0, "RTL and Python model disagree"
    assert f["enob"] > 7.9


@cocotb.test()
async def test_ramp_dnl_inl(dut):
    """Ramp: DNL and INL from the RTL, and every code equal to the Python model."""
    model = SarAdc()
    vins = ramp_inputs()
    codes = await run_adc(dut, vins)
    mismatches = int(np.sum(codes != model.convert_array(vins)))
    r = dnl_inl(codes, N)
    dut._log.info(f"RTL: DNL {np.abs(r['dnl']).max():.3f} LSB, INL {np.abs(r['inl']).max():.3f} LSB, "
                  f"missing codes {r['missing_codes']}")
    dut._log.info(f"RTL vs Python model: {mismatches} of {len(codes)} codes differ")
    assert mismatches == 0
    assert np.abs(r["dnl"]).max() < 0.01 and r["missing_codes"] == 0


@cocotb.test()
async def test_offset_correlation(dut):
    """With a comparator offset set in the RTL, the Python model with the same offset
    must still give exactly the same codes (runs in the offset build)."""
    offset = float(os.environ["ADC_OFFSET"])
    model = SarAdc(comp_offset=offset)
    vins = ramp_inputs(hits=8)
    codes = await run_adc(dut, vins)
    expected = model.convert_array(vins)
    mismatches = int(np.sum(codes != expected))
    shift = np.mean(codes - SarAdc().convert_array(vins))
    dut._log.info(f"offset {offset * 1e3:.2f} mV ({offset / LSB:.1f} LSB): mean code shift {shift:+.2f}, "
                  f"RTL vs model mismatches {mismatches}")
    assert mismatches == 0


def run(build_name, testcases, offset=0.0):
    from cocotb_tools.runner import get_runner, get_results
    runner = get_runner("icarus")
    build_dir = ROOT / "tests" / "sim_build" / build_name
    runner.build(
        sources=[ROOT / "rtl" / f for f in ("sar_adc_top.sv", "sar_logic.v", "sar_analog_rnm.sv")],
        hdl_toplevel="sar_adc_top",
        build_args=["-g2012"],
        parameters={"OFFSET": offset},
        build_dir=build_dir,
        timescale=("1ns", "1ps"),
        always=True,
    )
    results = runner.test(
        hdl_toplevel="sar_adc_top",
        test_module="test_sar_adc",
        testcase=testcases,
        test_dir=ROOT / "tests",
        build_dir=build_dir,
        extra_env={"ADC_OFFSET": str(offset)},
    )
    total, failed = get_results(results)
    assert failed == 0, f"{failed} of {total} cocotb tests failed in the {build_name} build"
    print(f"\n>>> {build_name} build: {total} tests, {failed} failed\n")


def test_ideal():          # pytest entry points (used by CI in part 2.6)
    run("ideal", ["test_sine_enob", "test_ramp_dnl_inl"])


def test_offset():         # same RTL rebuilt with a 2 LSB comparator offset
    run("offset", ["test_offset_correlation"], offset=2 * LSB)


if __name__ == "__main__":
    test_ideal()
    test_offset()
