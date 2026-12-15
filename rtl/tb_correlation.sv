// Step 4.6: run the SystemVerilog ADC model (sar_adc_top) on a list of input
// voltages and write one output code per input, for the code-by-code comparison
// with the transistor-level ADC (top/correlation.py).
//   vvp -n tb_correlation.vvp +vin=<file with one voltage per line> +out=<codes file>
`timescale 1ns/1ps
module tb_correlation;
    localparam real T_CLK = 1000.0 / 12.0;
    logic clk = 0, rst_n = 0, start = 0, done;
    logic [7:0] code;
    real vin = 0.0, v;
    string fin, fout;
    int fi, fo, n = 0, k = 0, r;
    real vlist [$];

    sar_adc_top #(.N(8), .VREF(1.2)) dut (.*);
    always #(T_CLK / 2) clk = ~clk;

    initial begin
        if (!$value$plusargs("vin=%s", fin) || !$value$plusargs("out=%s", fout)) begin
            $display("usage: vvp -n tb_correlation.vvp +vin=FILE +out=FILE");
            $finish;
        end
        fi = $fopen(fin, "r");
        while (!$feof(fi)) begin
            r = $fscanf(fi, "%f\n", v);
            if (r == 1) vlist.push_back(v);
        end
        $fclose(fi);
        n = vlist.size();
        fo = $fopen(fout, "w");
        vin = vlist[0];
        repeat (2) @(posedge clk);
        rst_n = 1;
        @(posedge clk) start <= 1;
        while (k < n) begin
            @(posedge clk);
            if (done) begin                 // code of the input sampled for this conversion
                $fdisplay(fo, "%0d", code);
                k++;
                if (k < n) vin = vlist[k];
            end
        end
        $fclose(fo);
        $display("converted %0d inputs", n);
        $finish;
    end
endmodule
