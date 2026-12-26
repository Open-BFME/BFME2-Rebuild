// FXShaderParameterList.h: the list an FXShader's parameters are appended to. Only Append is recovered:
// 0x00082EB8 (61 bytes) copies a 0x24-byte FXShaderParameter onto the end; TextureMapperClass::Convert_To_FXShader
// (0x00187690, 0x00187850, 0x00187AD0) and FXShaderAsset::Load (0x00151915) call it. Only the begin/end pointers are recovered, so
// no code may construct or size one; it is only ever used through a pointer or reference.
#pragma once
#ifndef BFME2_FXSHADERPARAMETERLIST_H
#define BFME2_FXSHADERPARAMETERLIST_H

namespace FXShader { struct Parameter; }
class AsciiString;

class FXShaderParameterList
{
public:
	void Append(const FXShader::Parameter &parameter);		// 0x00082EB8
	FXShader::Parameter *Find(const AsciiString &name);		// 0x00199FCC

private:
	FXShader::Parameter *m_begin;		// +0x00
	FXShader::Parameter *m_end;		// +0x04
};

#endif
