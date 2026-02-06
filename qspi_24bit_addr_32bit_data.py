#!/usr/bin/env python3
"""
QSPI 24-bit Address 32-bit Data Generator
Generates QSPI VCD files with specific address and data formats

Key Features:
- Sample data at SCK posedge (rising edge)
- Send data at SCK negedge (falling edge)
- 10MHz SCLK (50ns period, 50% duty cycle)
- 300ns CSN-->SCK delay
- 300ns SCK-->CSN delay
- 300ns CSN posedge  --> CSN negedge
- 300ns gaps between bytes
- LSB bit set to 0 at SCK negedge after last bit
- QSPI modes: single for CMD/ADDR, quad for data
- Address: 24-bit total (8-bit per byte, 3 bytes with gaps)
- Data: 32-bit per data item (quad mode, 8 cycles per data)

Usage:
python qspi_24bit_addr_32bit_data.py [OPTIONS]

Examples:
  # Default command sequence
  python qspi_24bit_addr_32bit_data.py
  
  # Custom command, address, and data
  python qspi_24bit_addr_32bit_data.py -c "03" -a "123456" -d "AABBCCDD EEFF0011"
  
  # Interactive mode
  python qspi_24bit_addr_32bit_data.py -i
"""

import sys
import argparse
from datetime import datetime

def generate_qspi_vcd(cmd, addr, data_list, filename="qspi_24bit_32bit_output.vcd"):
    """
    Generate QSPI VCD file with 24-bit address and 32-bit data
    
    Args:
        cmd (str): Command byte in hex format
        addr (str): Address bytes in hex format (24-bit total, space-separated)
        data_list (list): List of 32-bit data items in hex format
        filename (str): Output VCD filename
    """

    try:
        # Validate and convert hex inputs
        cmd_int = int(cmd, 16)
        
        # Process address: should be 24-bit total (3 bytes)
        addr_parts = addr.split()
        if len(addr_parts) != 3:
            print(f"Error: Address must be 3 bytes (24-bit total), got {len(addr_parts)} bytes")
            return False
        addr_ints = [int(a, 16) for a in addr_parts]
        
        # Process data: each item should be 32-bit
        data_ints = []
        for data in data_list:
            # Remove spaces from 32-bit data (e.g., "AABBCCDD" not "AA BB CC DD")
            data_clean = data.replace(' ', '')
            if len(data_clean) != 8:  # 8 hex chars = 32 bits
                print(f"Error: Data must be 32-bit (8 hex chars), got {len(data_clean)} chars for '{data}'")
                return False
            data_ints.append(int(data_clean, 16))
            
    except ValueError as e:
        print(f"Error: Invalid hex format - {e}")
        return False
    
    # Timing parameters (in nanoseconds)
    SCLK_PERIOD = 50        # 10MHz period
    SCLK_HIGH = 25          # 50% duty cycle - high time
    SCLK_LOW = 25           # 50% duty cycle - low time
    CSN_TO_SCK_DELAY = 300   # CSN falling to first SCK rising
    CSN_HOLD_TIME = 300      # CSN hold time (delay from 0 to CSN toggle and from CSN toggle to end)
    BYTE_GAP = 300          # Gap between bytes
    
    # Generate VCD content
    vcd_content = []
    
    # VCD header
    vcd_content.append(f"$date\n{datetime.now().strftime('%Y-%m-%d')}\n$end")
    vcd_content.append("$version\nQSPI 24-bit Address 32-bit Data Generator\n$end")
    vcd_content.append(f"$comment\nQSPI command: {cmd}, address: {addr}, data: { ' '.join(data_list)}\n$end")
    vcd_content.append("$timescale\n1ns $end")
    vcd_content.append("$scope module qspi $end")
    vcd_content.append("$var wire 1 SCK SCK $end")
    vcd_content.append("$var wire 1 CSN CSN $end")
    vcd_content.append("$var wire 1 D0 DQ0 $end")
    vcd_content.append("$var wire 1 D1 DQ1 $end")
    vcd_content.append("$var wire 1 D2 DQ2 $end")
    vcd_content.append("$var wire 1 D3 DQ3 $end")
    vcd_content.append("$upscope $end")
    vcd_content.append("$enddefinitions $end")
    
    # Initial state: CSN HIGH, SCK LOW, all DQs LOW
    time = 0
    vcd_content.append(f"#{time}")
    vcd_content.append("0SCK")
    vcd_content.append("1CSN")
    vcd_content.append("0D0")
    vcd_content.append("0D1")
    vcd_content.append("0D2")
    vcd_content.append("0D3")
    
    # CSN falls (start of transaction)
    time += CSN_HOLD_TIME
    vcd_content.append(f"#{time}")
    vcd_content.append("0CSN")
    
    # CSN--->SCK delay
    time += CSN_TO_SCK_DELAY
    
    def send_single_mode(byte_value, label):
        """Send a byte in single mode (only DQ0)"""
        nonlocal time, vcd_content
        
        # Start with MSB
        current_bit_pos = 7
        current_bit = (byte_value >> current_bit_pos) & 0x01
        
        # Set initial DQ0 value
        vcd_content.append(f"#{time}")
        vcd_content.append(f"{current_bit}D0")
        
        # Generate 8 clock cycles
        for bit_idx in range(8):
            # SCK posedge - DATA SAMPLED HERE
            time += SCLK_LOW
            vcd_content.append(f"#{time}")
            vcd_content.append("1SCK")
            
            # SCK negedge - DATA CHANGED HERE
            time += SCLK_HIGH
            vcd_content.append(f"#{time}")
            vcd_content.append("0SCK")
            
            # Update to next bit or set to 0 for LSB
            if bit_idx < 7:
                current_bit_pos -= 1
                next_bit = (byte_value >> current_bit_pos) & 0x01
                vcd_content.append(f"{next_bit}D0")
            else:
                # Set LSB to 0 at SCK negedge
                vcd_content.append("0D0")
    
    def send_quad_mode_32bit(data_value, label):
        """Send a 32-bit data item in quad mode (DQ0-DQ3)"""
        nonlocal time, vcd_content
        
        # Send 32 bits in quad mode (8 cycles, 4 bits per cycle)
        for cycle in range(8):
            # Calculate current 4-bit nibble (MSB first)
            nibble_pos = 28 - (cycle * 4)  # Start from bit 28 (32-bit MSB)
            nibble = (data_value >> nibble_pos) & 0x0F
            
            # Extract individual bits for DQ0-DQ3
            d3 = (nibble >> 3) & 0x01
            d2 = (nibble >> 2) & 0x01
            d1 = (nibble >> 1) & 0x01
            d0 = nibble & 0x01
            
            # Set DQ values before clock
            vcd_content.append(f"#{time}")
            vcd_content.append(f"{d0}D0")
            vcd_content.append(f"{d1}D1")
            vcd_content.append(f"{d2}D2")
            vcd_content.append(f"{d3}D3")
            
            # SCK posedge - DATA SAMPLED HERE
            time += SCLK_LOW
            vcd_content.append(f"#{time}")
            vcd_content.append("1SCK")
            
            # SCK negedge - DATA CHANGED HERE
            time += SCLK_HIGH
            vcd_content.append(f"#{time}")
            vcd_content.append("0SCK")
        
        # Set all DQs to 0 at SCK negedge (LSB fix)
        vcd_content.append("0D0")
        vcd_content.append("0D1")
        vcd_content.append("0D2")
        vcd_content.append("0D3")
    
    # Send command in single mode
    send_single_mode(cmd_int, "CMD")
    
    # Add byte gap
    time += BYTE_GAP
    
    # Send address in single mode (24-bit total, 3 bytes)
    for addr_idx, addr_byte in enumerate(addr_ints):
        send_single_mode(addr_byte, f"ADDR{addr_idx}")
        # Add byte gap between address bytes
        if addr_idx < len(addr_ints) - 1:
            time += BYTE_GAP
    
    # Add byte gap before data
    time += BYTE_GAP
    
    # Send data in quad mode (32-bit per item)
    for data_idx, data_value in enumerate(data_ints):
        send_quad_mode_32bit(data_value, f"DATA{data_idx}")
        # Add byte gap between data items
        if data_idx < len(data_ints) - 1:
            time += BYTE_GAP
    
    # SCK--->CSN delay after last byte (CSN hold time)
    time += CSN_HOLD_TIME
    
    # CSN rises (end of transaction)
    vcd_content.append(f"#{time}")
    vcd_content.append("1CSN")
    
    # Reset signals
    time += CSN_HOLD_TIME
    vcd_content.append(f"#{time}")
    vcd_content.append("0D0")
    vcd_content.append("0D1")
    vcd_content.append("0D2")
    vcd_content.append("0D3")
    
    # Add VCD close command
    vcd_content.append("$vcdclose $end")
    
    # Write to file with UTF-8 encoding
    try:
        with open(filename, 'w', encoding='utf-8') as f:
            f.write('\n'.join(vcd_content))
        
        print("\nQSPI VCD file generated successfully:")
        print(f"  File: {filename}")
        print(f"  Command: 0x{cmd.upper()}")
        print(f"  Address: { ' '.join([f'0x{a.upper()}' for a in addr_parts])} (24-bit total)")
        print(f"  Data: { ' '.join([f'0x{d.upper()}' for d in data_list])} (32-bit per item)")
        print(f"  Total bytes: 1 (CMD) + 3 (ADDR) + {len(data_ints)} (DATA)")
        print("")
        print("Timing Parameters:")
        print("  SCLK: 10MHz (50ns period, 50% duty cycle)")
        print("  SCLK High: 25ns, SCLK Low: 25ns")
        print("  CSN--->SCK delay: 300ns")
        print(f"  CSN hold time (SCK--->CSN delay): {CSN_HOLD_TIME}ns")
        print("  Byte gap: 300ns")
        print("  Sample: SCK posedge (rising)")
        print("  Data change: SCK negedge (falling)")
        print("  LSB fix: Set to 0 at SCK negedge after last bit")
        print("  Modes: CMD=single, ADDR=single (8-bit), DATA=quad (32-bit)")
        return True
        
    except IOError as e:
        print(f"Error writing to file: {e}")
        return False


def interactive_mode():
    """
    Run in interactive mode for user input
    """
    print("QSPI 24-bit Address 32-bit Data Generator - Interactive Mode")
    print("=" * 60)
    
    # Default values
    default_cmd = "32"
    default_addr = "00 C0 00"  # 24-bit total
    default_data = "5AA57887 3CC33CC3 DEADBEEF"  # 32-bit items
    
    # Get user input
    cmd = input(f"Enter command byte (hex, default: {default_cmd}): ") or default_cmd
    addr = input(f"Enter address bytes (3 bytes, hex, space-separated, default: {default_addr}): ") or default_addr
    data = input(f"Enter data items (32-bit each, hex, space-separated, default: {default_data}): ") or default_data
    filename = input("Enter output filename (default: qspi_24bit_32bit_output.vcd): ") or "qspi_24bit_32bit_output.vcd"
    
    # Process data list
    data_list = data.split()
    
    return cmd, addr, data_list, filename


def main():
    """
    Main function with command line argument handling
    """
    parser = argparse.ArgumentParser(
        description="QSPI 24-bit Address 32-bit Data Generator",
        formatter_class=argparse.RawDescriptionHelpFormatter
    )
    
    parser.add_argument('-c', '--command', default='32',
                      help='Command byte in hex format (default: 32)')
    parser.add_argument('-a', '--address', default='00 C0 00',
                      help='Address bytes (3 bytes, 24-bit total, space-separated)')
    parser.add_argument('-d', '--data', default='5AA57887 3CC33CC3 DEADBEEF',
                      help='Data items (32-bit each, space-separated)')
    parser.add_argument('-o', '--output', default='qspi_24bit_32bit_output.vcd',
                      help='Output VCD filename')
    parser.add_argument('-i', '--interactive', action='store_true',
                      help='Use interactive mode for input')
    
    args = parser.parse_args()
    
    if args.interactive:
        result = interactive_mode()
        if result:
            cmd, addr, data_list, filename = result
            generate_qspi_vcd(cmd, addr, data_list, filename)
    else:
        cmd = args.command.strip()
        addr = args.address.strip()
        data_list = args.data.strip().split()
        filename = args.output
        generate_qspi_vcd(cmd, addr, data_list, filename)


if __name__ == "__main__":
    main()
