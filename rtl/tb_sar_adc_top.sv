// Part 2.4 check: complete ADC (logic + analog model) with a slow ramp,
// 64 samples per code, running continuously at 1 MS/s.
`timescale 1ns/1ps
module tb_sar_adc_top;
    localparam int  N = 8, HITS = 64;
    localparam real VREF = 1.2, LSB = VREF / 256.0;
    localparam real T_CLK = 1000.0 / 12.0;

    logic clk = 0, rst_n = 0, start = 0, done;
    logic [N-1:0] code;
    real vin = 0.0;
    int k = 0, expected, errors = 0, nonmono = 0, last = -1, distinct = 0;
    int hist [0:255];

    sar_adc_top #(.N(N), .VREF(VREF)) dut (.*);

    always #(T_CLK / 2) clk = ~clk;

    // Optional waveform of the first 4 conversions: vvp -n tb_sar_adc_top.vvp +vcd
    initial if ($test$plusargs("vcd")) begin
        $dumpfile("tb_sar_adc_top.vcd");
        $dumpvars(0, tb_sar_adc_top);
        #4200 $dumpoff;
    end

    initial begin
        for (int c = 0; c < 256; c++) hist[c] = 0;
        vin = 0.5 * LSB / HITS;                     // ramp starts half a step in
        repeat (2) @(posedge clk);
        rst_n = 1;
        @(posedge clk) start <= 1;                  // run continuously
        while (k < 256 * HITS) begin
            @(posedge clk);
            if (done) begin
                // code belongs to the vin that was sampled for this conversion
                expected = int'($floor((k + 0.5) / HITS));
                if (code != expected) errors++;
                if (last >= 0 && int'(code) < last) nonmono++;   // int cast: code is unsigned
                last = int'(code);
                hist[code]++;
                k++;
                vin = (k + 0.5) * LSB / HITS;      // next ramp step
            end
        end
        start <= 0;
        for (int c = 0; c < 256; c++) if (hist[c] > 0) distinct++;
        $display("conversions: %0d (%0d per code), simulated time %.2f ms", k, HITS, $realtime / 1.0e6);
        $display("codes seen: %0d of 256, wrong codes: %0d, non-monotonic steps: %0d",
                 distinct, errors, nonmono);
        $display("hits per code: code 1 = %0d, code 128 = %0d, code 254 = %0d (ideal %0d)",
                 hist[1], hist[128], hist[254], HITS);
        if (errors == 0 && nonmono == 0 && distinct == 256)
            $display("PASS: complete ADC (SAR logic + analog RNM) matches the ideal transfer curve");
        else
            $display("FAIL");
        $finish;
    end
endmodule
