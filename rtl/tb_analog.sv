// Part 2.2 check: drive the analog model by hand with a binary search
// (what the SAR logic will do in part 2.3) and compare with the ideal code.
`timescale 1ns/1ps
module tb_analog;
    localparam int  N = 8;
    localparam real VREF = 1.2;
    localparam real LSB = VREF / 256.0;

    real vin;
    logic sample = 1, comp_clk = 0, comp_out;
    logic [N-1:0] dac_bits = '0;
    int errors = 0;

    sar_analog_rnm #(.N(N), .VREF(VREF)) dut (.*);

    task automatic convert(input real v, output int code);
        vin = v;
        sample = 1; #10; sample = 0; #1;           // track, then hold
        dac_bits = '0;
        for (int i = N - 1; i >= 0; i--) begin
            dac_bits[i] = 1'b1;                     // guess
            #1 comp_clk = 1; #1 comp_clk = 0; #1;   // compare
            if (!comp_out) dac_bits[i] = 1'b0;      // too high: clear
        end
        code = dac_bits;
    endtask

    initial begin
        real tests [0:5];
        int code, expected;
        tests[0] = 0.0; tests[1] = 0.3; tests[2] = 0.6;
        tests[3] = 0.75; tests[4] = 0.9; tests[5] = 1.1999;
        for (int k = 0; k < 6; k++) begin
            convert(tests[k], code);
            expected = int'($floor(tests[k] / LSB));
            $display("vin = %6.4f V -> code %3d (expected %3d) %s",
                     tests[k], code, expected, code == expected ? "OK" : "FAIL");
            if (code != expected) errors++;
        end
        if (errors == 0) $display("PASS: analog RNM converts all test voltages correctly");
        else             $display("FAIL: %0d errors", errors);
        $finish;
    end
endmodule
