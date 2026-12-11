// cl: /O2 /G6 /GS
// cl-arch: x87
// Generated from the ledger; map snapshot c591f7146f88c8a8248ebb8ae22f0c978c22aed463db64e05ef57ff0dfae99cc
// object=O006B38F0 name-evidence=L
// Extents and edges are hypotheses; byte verification alone does not establish original TU boundaries.
// FUNCTION: BFME2 0x006B38F0 size=106 name=?LoadNumArrayWithRand@@YAXPAJKI@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B3960 size=54 name=?NumSift@@YAXPAJKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B39A0 size=370 name=?LoadStringArray@@YAPAKPAEIPAKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B3B20 size=169 name=?stradjust@@YAXPAKPAEKKE@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B3BD0 size=89 name=?str_is_less@@YAHPAKPAEKKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B3C30 size=343 name=?strsift@@YAXPAKPAEKKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B3D90 size=59 name=?ToggleBitRun@@YAXPAKKKI@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B3DD0 size=40 name=?FlipBitRun@@YAXPAKKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B3E00 size=533 name=?DoEmFloat@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4020 size=102 name=?thefunction@@YANNNH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4090 size=65 name=?fillRandom008747F0@@YAXPAH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B40E0 size=38 name=?CopyToAssign@@YAXQAY0GF@J0@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4110 size=149 name=?reduceMatrix@@YAXPAY0GF@H@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
void reduceMatrix(int (*costMatrix)[101])
{
	int row;
	int column;
	for (row = 0; row < 101; ++row) {
		int lowest = 0x7fffffff;
		for (column = 0; column < 101; ++column) {
			if (costMatrix[row][column] < lowest)
				lowest = costMatrix[row][column];
		}
		for (column = 0; column < 101; ++column)
			costMatrix[row][column] -= lowest;
	}
	for (column = 0; column < 101; ++column) {
		int lowest = 0x7fffffff;
		for (row = 0; row < 101; ++row) {
			if (costMatrix[row][column] < lowest)
				lowest = costMatrix[row][column];
		}
		if (lowest) {
			for (row = 0; row < 101; ++row)
				costMatrix[row][column] -= lowest;
		}
	}
}

// FUNCTION: BFME2 0x006B41B0 size=711 name=?first_assignments@@YAHQAY0GF@JQAY0GF@F@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4480 size=485 name=?second_assignments@@YAXQAY0GF@JQAY0GF@F@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4670 size=52 name=?mul@@YAGGG@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B46B0 size=104 name=?inv@@YAGG@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4720 size=124 name=?en_key_idea@@YAXQAG0@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B47A0 size=358 name=?de_key_idea@@YAXQAG0@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4910 size=558 name=?cipher_idea@@YAXQAG00@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4B40 size=158 name=?create_text_line@@YAXPADJ@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4BE0 size=84 name=?create_text_block@@YAXPADKG@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4C40 size=50 name=?SetCompBit@@YAXPAEKD@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4C80 size=26 name=?GetCompBit@@YAHPAEK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4CA0 size=169 name=?do_mid_forward@@YAXH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4D50 size=159 name=?do_out_forward@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4DF0 size=10 name=?do_forward_pass@@YAXH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B4E00 size=744 name=?do_out_error@@YAXH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B50F0 size=294 name=?worst_pass_error@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B5220 size=153 name=?do_mid_error@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B52C0 size=468 name=?adjust_out_wts@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B54A0 size=421 name=?adjust_mid_wts@@YAXH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B5650 size=24 name=?do_back_pass@@YAXH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B5670 size=107 name=?move_wt_changes@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B56E0 size=325 name=?check_out_error@@YAHXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B5830 size=53 name=?bfmeClearAll@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B5870 size=171 name=?randomize_wts@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B5920 size=29 name=?bfme_skip_line@@YAPADPAD@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B5940 size=755 name=?read_data_file@@YAHXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B5C40 size=82 name=?LUFreeMem@@YAXPAN000@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B5CA0 size=409 name=?build_problem@@YAXQAY0GF@NHQAN@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B5E40 size=1541 name=?ludcmp@@YAHQAY0GF@NHQAHPAH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B6450 size=473 name=?lubksb@@YAXQAY0GF@NHQAHQAN@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B6630 size=70 name=?lusolve@@YAHQAY0GF@NHQAN@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B6680 size=188 name=?NumHeapSort@@YAXPAJKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B6740 size=204 name=?StrHeapSort@@YAXPAKPAEKKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B6810 size=385 name=?DoBitfieldIteration@@YAKPAK0J0@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B69A0 size=259 name=?TrapezoidIntegrate@@YANNNHNH@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B6AB0 size=106 name=?LoadAssignArrayWithRand@@YAXPAJK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B6B20 size=96 name=?Assignment@@YAXQAY0GF@J@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B6B80 size=151 name=?DoIDEAIteration@@YAKPAE00KKQAG1@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B6C20 size=1504 name=?DoHuffIteration@@YAKPAD00KKPAUhuff_node@@@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B7200 size=241 name=?DoNNetIteration@@YAKK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B7300 size=430 name=?DoLUIteration@@YAKPAN000K@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B74B0 size=87 name=?DoNumSortIteration@@YAKPAJKI@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B7510 size=141 name=?DoStringSortIteration@@YAKPAEIK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B75A0 size=483 name=?DoBitops@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B7790 size=277 name=?DoFPUTransIteration@@YAKPAN0K@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B78B0 size=62 name=?DoAssignIteration@@YAKPAJK@Z evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B78F0 size=614 name=?DoIDEA@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B7B60 size=612 name=?DoHuffman@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B7DD0 size=222 name=?DoNNET@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B7EB0 size=946 name=?DoLU@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8270 size=404 name=?DoNumSort@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8410 size=361 name=?DoStringSort@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8580 size=507 name=?DoFourier@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
// FUNCTION: BFME2 0x006B8780 size=463 name=?DoAssign@@YAXXZ evidence=N:ledger tier=B hypothesis:mm1-libs-upstream-path
