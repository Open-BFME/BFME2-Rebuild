#pragma once

#include "VP6/VP6BoolCoder.h"

// The VP6 playback library: decoder instance, post-processor, quantizer and
// memory hooks. The library is C++ code exporting a C interface, so its entry
// points keep C linkage.

// An allocator the host can install in place of the game heap.
class DuckMemoryAllocator;

// Picture geometry shared by the decoder and the post-processor.
struct CONFIG_TYPE
{
	unsigned int VideoFrameWidth;
	unsigned int VideoFrameHeight;
	unsigned int YStride;
	unsigned int UVStride;
	unsigned int HScale;
	unsigned int HRatio;
	unsigned int VScale;
	unsigned int VRatio;
	unsigned int ExpandedFrameWidth;
	unsigned int ExpandedFrameHeight;
	unsigned int OutputScaling;
	int Interlaced;
	unsigned int ScaleWidth;
	unsigned int ScaleHeight;
};

// Dequantisation and scan-order state of one decoder.
struct QUANTIZER
{
	int FrameQIndex;
	int LastFrameQIndex;
	unsigned char reserved0[48];
	int ThisFrameQualityValue;
	int QThreshTable[64];
	const int *transIndex;
	unsigned char quant_index[64];
	unsigned char *dequant_coeffsAligned0;
	unsigned char *dequant_coeffsAligned1;
	unsigned char *dequant_coeffsAlloc0;
	unsigned char *dequant_coeffsAlloc1;
	unsigned char reserved1[2048];
};

struct POSTPROC_INSTANCE
{
	int PostProcessingLevel;
	int FrameType;
	int ProcessingMode;
	int FrameQIndex;
	unsigned char *SourceBuffer;
	unsigned char *DestinationBuffer;
	unsigned char *FragInfo;
	unsigned int FragInfoElementSize;
	unsigned int FragInfoCodedMask;
	int *FragQIndex;
	int *FragmentVariances;
	unsigned char *FragDeblockingFlag;
	int *BoundingValuePtr;
	int *FiltBoundingValue;
	int *DeblockValuePtr;
	int *DeblockBoundingValue;
	CONFIG_TYPE Configuration;
	unsigned int ReconYDataOffset;
	unsigned int ReconUDataOffset;
	unsigned int ReconVDataOffset;
	unsigned int YPlaneFragments;
	unsigned int UVPlaneFragments;
	unsigned int UnitFragments;
	unsigned int HFragments;
	unsigned int VFragments;
	unsigned int YStride;
	unsigned int UVStride;
	int *FiltBoundingValueAlloc;
	int *DeblockBoundingValueAlloc;
	int *FragQIndexAlloc;
	int *FragmentVariancesAlloc;
	unsigned char *FragDeblockingFlagAlloc;
	unsigned int MVBorder;
	unsigned char *PostProcessBufferAlloc;
	unsigned char *PostProcessBuffer;
	int DeInterlaceMode;
	int AddNoiseMode;
};

// One decoder instance.
struct PB_INSTANCE
{
	unsigned char reserved0[316];
	QUANTIZER *quantizer;
	unsigned char reserved1[96];
	int PostProcessingLevel;
	unsigned int ProcessorFrequency;
	int CPUFree;
	unsigned char reserved2[4];
	CONFIG_TYPE Configuration;
	unsigned char reserved3[52];
	unsigned int ReconYDataOffset;
	unsigned int ReconUDataOffset;
	unsigned int ReconVDataOffset;
	unsigned char reserved4[28];
	unsigned char *ThisFrameRecon;
	unsigned char reserved5[18188];
};

#ifdef __cplusplus
extern "C" {
#endif

const char *VP60D_GetVersionNumber();
unsigned char *GetThisFrameReconPtr(PB_INSTANCE *pbi);
unsigned char *GetThisFrameReconUPtr(PB_INSTANCE *pbi);
unsigned char *GetThisFrameReconVPtr(PB_INSTANCE *pbi);

void duck_mem_set_allocator(DuckMemoryAllocator *allocator);
DuckMemoryAllocator *duck_mem_get_allocator();

void SetPPInterlacedMode(POSTPROC_INSTANCE *ppi, int interlaced);
void SetDeInterlaceMode(POSTPROC_INSTANCE *ppi, int mode);
void SetAddNoiseMode(POSTPROC_INSTANCE *ppi, int mode);

void VP6_BuildQuantIndex_Generic(QUANTIZER *q);

void InitVPUtil();

void VP6_StartEncode(VP6BoolEncoder *coder, unsigned char *buffer);
void InitHeaderBuffer(VP6BoolDecoder *decoder, const unsigned char *data);

void fillidctconstants();
void UtilMachineSpecificConfig();

#ifdef __cplusplus
}
#endif
