// Part 2.3 check: test the SAR logic on its own for ALL 256 codes.
// The comparator is an ideal digital stand-in: "is the target code >= the trial code?"
`timescale 1ns/1ps
module tb_sar_logic;
    localparam int N = 8;
    localparam real T_CLK = 1000.0 / 12.0;   // 12 MHz clock, period in ns

    logic clk = 0, rst_n = 0, start = 0, comp;
    logic sample, done;
    logic [N-1:0] dac_bits, code;
    int target, errors = 0, cycles;

    sar_logic #(.N(N), .SAMPLE_CYCLES(3)) dut (.*);

    always #(T_CLK / 2) clk = ~clk;
    always @(negedge clk) comp <= (target >= dac_bits);   // decides on the falling edge

    initial begin
        target = 0;
        repeat (2) @(posedge clk);
        rst_n = 1;
        for (target = 0; target < 2 ** N; target++) begin
            @(posedge clk) start <= 1;
            @(posedge clk) start <= 0;
            while (!done) @(posedge clk);
            if (code !== target) begin
                errors++;
                $display("FAIL: target %0d -> code %0d", target, code);
            end
        end
        $display("tested %0d codes, %0d errors", 2 ** N, errors);

        // Continuous mode: hold start high and measure the time between results
        target = 100;
        @(posedge clk) start <= 1;
        do @(posedge clk); while (!done);      // first result
        cycles = 0;
        do begin @(posedge clk); cycles++; end while (!done);
        start <= 0;
        $display("continuous mode: one result every %0d clock cycles = %.0f ns -> %.2f MS/s",
                 cycles, cycles * T_CLK, 1000.0 / (cycles * T_CLK));
        if (cycles != 12) errors++;
        if (errors == 0) $display("PASS: SAR logic finds every code 0 to 255 at 1 MS/s");
        else             $display("FAIL: %0d errors", errors);
        $finish;
    end
endmodule
