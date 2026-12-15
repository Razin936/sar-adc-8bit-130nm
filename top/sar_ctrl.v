// Digital wrapper for the transistor-level ADC (Step 4.3), run inside ngspice with
// d_cosim (compiled by Verilator via ngspice's vlnggen script).
//
// - sar_logic: the unchanged SAR state machine from Step 2 (rtl/sar_logic.v)
// - comparator latch: the StrongARM outputs are both low while it resets and one
//   goes high when it decides; the latch keeps the last decision for sar_logic,
//   which reads it on the next rising clock edge
// - DAC drive: while sampling the word is held at 0x80 (midscale, see
//   model/diff_sar.py); P side bnK = bit K, N side bnK = not bit K
// - comparator clock = not clk: the DAC settles while clk is high, the comparator
//   decides while clk is low
// Only single-bit ports, so the d_cosim port list is simple.
module sar_ctrl (
    input  wire clk,
    input  wire rst_n,
    input  wire outp,       // comparator outputs
    input  wire outn,
    output wire sample,     // bootstrap switches: track when 1
    output wire sample_b,
    output wire comp_clk,
    output wire bp7, output wire bp6, output wire bp5, output wire bp4,
    output wire bp3, output wire bp2, output wire bp1, output wire bp0,
    output wire bm7, output wire bm6, output wire bm5, output wire bm4,
    output wire bm3, output wire bm2, output wire bm1, output wire bm0,
    output wire c7, output wire c6, output wire c5, output wire c4,
    output wire c3, output wire c2, output wire c1, output wire c0,
    output wire done
);
    reg comp_q;
    wire [7:0] dac_bits, code;

    /* verilator lint_off LATCH */
    always @(outp or outn)
        if (outp && !outn)      comp_q = 1'b1;
        else if (outn && !outp) comp_q = 1'b0;
    /* verilator lint_on LATCH */

    sar_logic #(.N(8), .SAMPLE_CYCLES(3)) logic_i (
        .clk(clk), .rst_n(rst_n), .start(1'b1), .comp(comp_q),
        .sample(sample), .dac_bits(dac_bits), .code(code), .done(done));

    wire [7:0] w = sample ? 8'h80 : dac_bits;
    assign sample_b = ~sample;
    assign comp_clk = ~clk;
    assign {bp7, bp6, bp5, bp4, bp3, bp2, bp1, bp0} = w;
    assign {bm7, bm6, bm5, bm4, bm3, bm2, bm1, bm0} = ~w;
    assign {c7, c6, c5, c4, c3, c2, c1, c0} = code;
endmodule
