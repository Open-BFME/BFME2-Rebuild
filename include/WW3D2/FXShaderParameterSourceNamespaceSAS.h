// The skinned-shader parameter namespace. Its nested namespaces each bind
// shader parameters from a different source (matrices, camera, lights, shadow,
// skeleton) and share the two-slot namespace interface.
#pragma once
#ifndef BFME2_FX_SHADER_PARAMETER_SOURCE_NAMESPACE_SAS_H
#define BFME2_FX_SHADER_PARAMETER_SOURCE_NAMESPACE_SAS_H

#include <d3dx9math.h>
#include "WW3D2/FXShaderParameterSourceNamespace.h"

struct ID3DXEffect;

class FXShaderParameterSourceNamespaceSAS : public FXShaderParameterSourceNamespace
{
public:
	virtual void ResolveBindings(const char *name, const char *parameter, FXShaderParameterBinder *binder);

	class SourceNamespace_Shadow : public FXShaderParameterSourceNamespace
	{
	public:
		virtual void ResolveBindings(const char *name, const char *parameter, FXShaderParameterBinder *binder);

		void Apply_Shadow_Matrix(ID3DXEffect *effect, const char *parameter);

	private:
		int m_reserved;				// +0x04
		D3DXMATRIX ShadowMatrix;	// +0x08
	};

	class SourceNamespace_Skeleton : public FXShaderParameterSourceNamespace
	{
	public:
		virtual void ResolveBindings(const char *name, const char *parameter, FXShaderParameterBinder *binder);

		void Apply_Bone_Count(ID3DXEffect *effect, const char *parameter);

	private:
		int m_reserved[5];			// +0x04
		int BoneCount;				// +0x18
	};
};

#endif
