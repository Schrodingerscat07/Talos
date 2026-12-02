#include "ResearchMotorAnim.h"
#include "Animation/AnimSingleNodeInstanceProxy.h"
#include "BoneContainer.h"

// Apply local offsets inside pose evaluation, before the avatar's existing
// post-process graph. No game-thread UObject reads occur during evaluation.
struct FResearchMotorProxy : FAnimSingleNodeInstanceProxy
{
    explicit FResearchMotorProxy(UAnimInstance* Instance) : FAnimSingleNodeInstanceProxy(Instance) {}
    // Each vector is in the local bone frame. Sum before exponentiating so
    // simultaneous axes do not depend on the order of the JSON channels.
    TMap<int32, FVector> RotationVectors;
    virtual void PreUpdate(UAnimInstance* Instance, float DeltaSeconds) override
    {
        FAnimSingleNodeInstanceProxy::PreUpdate(Instance, DeltaSeconds);
        RotationVectors.Reset();
        for (const auto& Channel : CastChecked<UResearchMotorAnim>(Instance)->Channels)
        {
            RotationVectors.FindOrAdd(Channel.MeshIndex, FVector::ZeroVector) +=
                Channel.Axis * FMath::DegreesToRadians(Channel.Degrees);
        }
    }
    virtual bool Evaluate(FPoseContext& Output) override
    {
        const bool Result = FAnimSingleNodeInstanceProxy::Evaluate(Output);
        for (const auto& Rotation : RotationVectors)
        {
            const auto Index = Output.Pose.GetBoneContainer().MakeCompactPoseIndex(FMeshPoseBoneIndex(Rotation.Key));
            if (Index.GetInt() == INDEX_NONE) continue;
            auto& Transform = Output.Pose[Index];
            Transform.SetRotation((Transform.GetRotation() * FQuat::MakeFromRotationVector(Rotation.Value)).GetNormalized());
        }
        return Result;
    }
};

FAnimInstanceProxy* UResearchMotorAnim::CreateAnimInstanceProxy() { return new FResearchMotorProxy(this); }
void UResearchMotorAnim::DestroyAnimInstanceProxy(FAnimInstanceProxy* Proxy) { delete Proxy; }
