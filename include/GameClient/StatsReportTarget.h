#pragma once
#ifndef BFME2_STATSREPORTTARGET_H
#define BFME2_STATSREPORTTARGET_H

class StatsReportTarget {
public:
	virtual ~StatsReportTarget();
	virtual void reset();
	virtual void flush();
};

#endif
